"""排程 job（api.md 第 9 節）：由 scheduler.py 定時執行，或由 Admin 手動觸發（8.4）。

每個 job 接受 now（假設的目前時間，None 為 DB 的 now()），回傳受影響的筆數。
三個販售排程都以 derive_sale_flow_status() 推導物品狀態，與上架、預約、取消的規則一致：

- start_sessions：進行中場次內的 pending_sale 物品（→ selling）
- end_sessions：有已結束場次、尚無有效交易的 pending_sale 與 selling 物品
  （仍有其他未結束場次者維持，否則依 preserve_deadline 轉 overdue_pending 或 waiting_disposal）
- expire_sales：超過 payment_deadline 的 pending_payment 交易轉 expired，物品重新推導

作法都是先查出候選物品（不加鎖），再逐件在各自的 transaction 內 lock_item、重新檢查並更新：
- 鎖定順序與預約、取消、確認付款相同（物品 → 交易）。若先整批 UPDATE sales 再處理物品，
  排程持有交易列的鎖去等物品，確認付款持有物品的鎖去等交易列，兩邊互相 deadlock。
- 候選清單查出後狀態可能已被其他請求改變，因此鎖住後才判斷；不符條件的物品不變更。
- 推導結果與目前狀態相同時不寫入 item_status，重複執行不產生多餘的歷程（冪等）。

物品與追蹤的三個排程：

- overdue_items：超過 claim_deadline 的 claiming 物品依類別轉 overdue_pending 或 waiting_disposal，
  超過 preserve_deadline 的 overdue_pending 物品轉 waiting_disposal；同樣逐件鎖住後重新檢查
- expire_tracks：超過 expires_at 的 active、paused 追蹤轉 expired
- notify_tracks：比對 active 追蹤與過去 24 小時內新登記的物品，寫入 notification 後寄信
"""

import logging
import threading
from collections.abc import Callable
from datetime import datetime

from psycopg import sql

from . import db
from .ids import lock_max_serial
from .item_status import (
    CLAIM_DEADLINE,
    PRESERVE_DEADLINE,
    change_status,
    decide_overdue_status,
    derive_sale_flow_status,
    lock_item,
)
from .mailer import send_mails, track_notification_mails
from .sales import PAYMENT_DEADLINE
from .tracks import TRACK_MATCHES_ITEM

logger = logging.getLogger(__name__)

JobFunction = Callable[[datetime | None], int]

# 判斷用的目前時間：參數 now 為 NULL 時取 DB 的 now()
NOW = sql.SQL("COALESCE(%(now)s::timestamptz, now())")

# 進行中場次（start_time ≤ now < end_time）內的 pending_sale 物品
STARTED_SESSION_ITEMS = sql.SQL(
    """
    SELECT DISTINCT si.item_id
    FROM selling_item AS si
    JOIN selling_session AS s ON s.session_id = si.session_id
    JOIN item AS i ON i.item_id = si.item_id
    WHERE i.current_status = 'pending_sale'
      AND s.start_time <= {now} AND {now} < s.end_time
    ORDER BY si.item_id
    """
).format(now=NOW)

# 有已結束場次（end_time ≤ now）的 pending_sale、selling 物品。pending_payment 的物品
# 不在此列：交易依原 payment_deadline 由 expire_sales 處理
ENDED_SESSION_ITEMS = sql.SQL(
    """
    SELECT DISTINCT si.item_id
    FROM selling_item AS si
    JOIN selling_session AS s ON s.session_id = si.session_id
    JOIN item AS i ON i.item_id = si.item_id
    WHERE i.current_status IN ('pending_sale', 'selling')
      AND s.end_time <= {now}
    ORDER BY si.item_id
    """
).format(now=NOW)

# 超過付款期限的 pending_payment 交易。邊界與 sales.lock_pending_sale 相同：
# now ≥ payment_deadline 即不能再付款或取消，由此 job 轉為 expired
OVERDUE_PAYMENT = sql.SQL("sa.status = 'pending_payment' AND {deadline} <= {now}").format(
    deadline=PAYMENT_DEADLINE, now=NOW
)


def rederive_items(candidates: sql.Composed, now: datetime | None) -> int:
    """逐件鎖住 candidates 查出的物品並重新推導狀態，回傳狀態有變的件數。"""
    with db.transaction() as cur:
        cur.execute(candidates, {"now": now})
        item_ids = [r["item_id"] for r in cur.fetchall()]

    affected = 0
    for item_id in item_ids:
        with db.transaction() as cur:
            item = lock_item(cur, item_id)
            if item is None:  # 查出候選之後被刪除
                continue
            if derive_sale_flow_status(cur, item_id, now) != item["current_status"]:
                affected += 1
    return affected


def start_sessions(now: datetime | None = None) -> int:
    return rederive_items(STARTED_SESSION_ITEMS, now)


def end_sessions(now: datetime | None = None) -> int:
    return rederive_items(ENDED_SESSION_ITEMS, now)


def expire_sales(now: datetime | None = None) -> int:
    """超過付款期限的交易逐筆轉 expired，回傳轉為 expired 的交易筆數。

    每筆交易：先 lock_item 鎖物品，再以 UPDATE 的條件重新確認交易仍是逾期的
    pending_payment（UPDATE 同時鎖住交易列）；等鎖期間被確認付款或取消時更新 0 筆，略過。
    """
    with db.transaction() as cur:
        cur.execute(
            sql.SQL(
                "SELECT sa.sale_id, sa.item_id FROM sales AS sa WHERE {overdue}"
                " ORDER BY sa.item_id, sa.sale_id"
            ).format(overdue=OVERDUE_PAYMENT),
            {"now": now},
        )
        sales = cur.fetchall()

    affected = 0
    for sale in sales:
        with db.transaction() as cur:
            lock_item(cur, sale["item_id"])
            cur.execute(
                sql.SQL(
                    "UPDATE sales AS sa SET status = 'expired'"
                    " WHERE sa.sale_id = %(sale_id)s AND {overdue}"
                ).format(overdue=OVERDUE_PAYMENT),
                {"sale_id": sale["sale_id"], "now": now},
            )
            if cur.rowcount == 0:
                continue
            derive_sale_flow_status(cur, sale["item_id"], now)
            affected += 1
    return affected


# ---------- overdue_items ----------

# 超過招領期限的 claiming 物品，與超過保存期限的 overdue_pending 物品。
# pending_sale、selling 不在此列：上架時已要求場次在保存期限前開始，由 end_sessions 處理
OVERDUE_ITEMS = sql.SQL(
    """
    SELECT i.item_id
    FROM item AS i
    JOIN type AS t ON t.type_id = i.type_id
    LEFT JOIN sell_rule AS sr ON sr.type_id = i.type_id
    WHERE (i.current_status = 'claiming' AND {claim_deadline} <= {now})
       OR (i.current_status = 'overdue_pending' AND {preserve_deadline} <= {now})
    ORDER BY i.item_id
    """
).format(claim_deadline=CLAIM_DEADLINE, preserve_deadline=PRESERVE_DEADLINE, now=NOW)

# 鎖住物品後重新確認：是否超過招領期限、類別的處理方式與保存期限
OVERDUE_FACTS = sql.SQL(
    """
    SELECT {claim_deadline} <= {now} AS claim_passed,
           t.overdue_action,
           {preserve_deadline} AS preserve_deadline,
           {now} AS now
    FROM item AS i
    JOIN type AS t ON t.type_id = i.type_id
    LEFT JOIN sell_rule AS sr ON sr.type_id = i.type_id
    WHERE i.item_id = %(item_id)s
    """
).format(claim_deadline=CLAIM_DEADLINE, preserve_deadline=PRESERVE_DEADLINE, now=NOW)


def overdue_items(now: datetime | None = None) -> int:
    """逐件鎖住候選物品並重新檢查，回傳狀態有變的件數。

    claiming 物品依 decide_overdue_status() 一次轉到最後的狀態（已超過保存期限的 sell 物品
    直接轉 waiting_disposal，歷程只多一筆）。overdue_pending 物品以 derive_sale_flow_status()
    重新推導，與場次結束、取消交易的規則一致。等鎖期間被登記領回等操作改變狀態的物品不變更。
    """
    with db.transaction() as cur:
        cur.execute(OVERDUE_ITEMS, {"now": now})
        item_ids = [r["item_id"] for r in cur.fetchall()]

    affected = 0
    for item_id in item_ids:
        with db.transaction() as cur:
            item = lock_item(cur, item_id)
            if item is None:  # 查出候選之後被刪除
                continue
            if item["current_status"] == "claiming":
                cur.execute(OVERDUE_FACTS, {"item_id": item_id, "now": now})
                facts = cur.fetchone()
                assert facts is not None
                if not facts["claim_passed"]:  # 等鎖期間類別規則被修改，期限延長
                    continue
                status = decide_overdue_status(
                    facts["overdue_action"], facts["preserve_deadline"], facts["now"]
                )
                change_status(cur, item_id, status, at=now)
                affected += 1
            elif item["current_status"] == "overdue_pending":
                if derive_sale_flow_status(cur, item_id, now) != "overdue_pending":
                    affected += 1
    return affected


# ---------- expire_tracks ----------

# 子查詢依 track_id 順序鎖住到期的追蹤，與 tracks.mark_found 的鎖定順序相同，避免 deadlock；
# 等鎖期間被改為 found 的追蹤，鎖到後重新檢查條件時排除
EXPIRE_TRACKS = sql.SQL(
    """
    UPDATE member_track SET status = 'expired'
    WHERE track_id IN (
        SELECT track_id FROM member_track
        WHERE status IN ('active', 'paused') AND expires_at <= {now}
        ORDER BY track_id
        FOR UPDATE
    )
    """
).format(now=NOW)


def expire_tracks(now: datetime | None = None) -> int:
    """回傳轉為 expired 的追蹤筆數。"""
    with db.transaction() as cur:
        cur.execute(EXPIRE_TRACKS, {"now": now})
        return cur.rowcount


# ---------- notify_tracks ----------

# 比對範圍：record_time 在 (now - 1 天, now] 的物品，即上次每日排程之後登記的物品。
# 修改追蹤條件後，新條件只用於之後登記的物品；暫停期間登記的物品在恢復後也不補通知。
#
# 只比對 active、未到期、會員帳號仍為 active 的追蹤，且物品須在追蹤建立後登記、仍為 claiming；
# 條件比對與登記領回時設為 found 共用 TRACK_MATCHES_ITEM。已通知過的組合（notification 的
# UNIQUE (track_id, item_id)）不再通知。
MATCHED_PAIRS = sql.SQL(
    """
    SELECT mt.track_id, i.item_id
    FROM member_track AS mt
    JOIN users AS u ON u.user_id = mt.user_id
    JOIN item AS i
      ON i.record_time > {now} - INTERVAL '1 day'
     AND i.record_time <= {now}
     AND i.record_time >= mt.created_at
    WHERE mt.status = 'active'
      AND mt.expires_at > {now}
      AND u.status = 'active'
      AND i.current_status = 'claiming'
      AND NOT EXISTS (
          SELECT 1 FROM notification AS n
          WHERE n.track_id = mt.track_id AND n.item_id = i.item_id
      )
      AND {matches}
    """
).format(now=NOW, matches=TRACK_MATCHES_ITEM)

# 鎖住候選的物品與追蹤（FOR KEY SHARE），寫入通知前不會被刪除（否則 INSERT 違反 FK、整批失敗）。
# 先物品（依 item_id）、再追蹤（依 track_id）：登記領回先 lock_item 再於 mark_found 鎖追蹤，
# 順序相同才不會 deadlock。FOR KEY SHARE 與 FOR UPDATE 互斥，鎖住期間登記領回、修改或暫停追蹤
# 都等排程 commit；不阻擋不經 FOR UPDATE 的一般 UPDATE。
LOCK_CANDIDATE_ITEMS = (
    "SELECT 1 FROM item WHERE item_id = ANY(%s) ORDER BY item_id FOR KEY SHARE"
)
LOCK_CANDIDATE_TRACKS = (
    "SELECT 1 FROM member_track WHERE track_id = ANY(%s) ORDER BY track_id FOR KEY SHARE"
)

# 鎖住後以新的快照重新比對，只寫入候選中仍符合的組合（候選之外的組合沒有先鎖，不在此寫入）。
# notification_id 為目前最大流水號（%(max_serial)s）依序加 1，呼叫端先以 lock_max_serial 取得鎖。
INSERT_NOTIFICATIONS = sql.SQL(
    """
    WITH matched AS (
        {matched_pairs}
          AND (mt.track_id, i.item_id) IN (
              SELECT * FROM unnest(%(track_ids)s::varchar[], %(item_ids)s::varchar[])
          )
    )
    INSERT INTO notification (notification_id, track_id, item_id, notify_date)
    SELECT 'NOTI' || lpad(m.serial::text, GREATEST(6, length(m.serial::text)), '0'),
           m.track_id, m.item_id, {now}
    FROM (
        SELECT track_id, item_id,
               %(max_serial)s + row_number() OVER (ORDER BY track_id, item_id) AS serial
        FROM matched
    ) AS m
    ON CONFLICT (track_id, item_id) DO NOTHING
    RETURNING notification_id
    """
).format(matched_pairs=MATCHED_PAIRS, now=NOW)

# 通知信的內容：收件會員與物品，欄位見 mailer.track_notification_mails()
NOTIFICATION_MAIL_ROWS = """
    SELECT u.email, u.user_name, n.track_id, i.item_id, i.name AS item_name,
           b.name AS found_building_name, au.user_name AS authority_name
    FROM notification AS n
    JOIN member_track AS mt ON mt.track_id = n.track_id
    JOIN users AS u ON u.user_id = mt.user_id
    JOIN item AS i ON i.item_id = n.item_id
    JOIN building AS b ON b.building_id = i.found_building_id
    JOIN users AS au ON au.user_id = i.authority_id
    WHERE n.notification_id = ANY(%s)
    ORDER BY u.user_id, n.track_id, i.item_id
"""


def notify_tracks(now: datetime | None = None) -> int:
    """寫入通知並寄信，回傳寫入的通知筆數。

    先查出候選的 (追蹤, 物品)，依序鎖住物品與追蹤後再重新比對並寫入（見 LOCK_CANDIDATE_ITEMS）。

    通知在一個 transaction 內寫入並 commit 後才寄信：寄信失敗（mailer 只寫 log）或寄信程式
    出錯都不影響已寫入的通知，也不會因 rollback 而寄出不存在的通知。
    """
    with db.transaction() as cur:
        max_serial = lock_max_serial(cur, "notification", "notification_id", "NOTI")
        cur.execute(MATCHED_PAIRS, {"now": now})
        pairs = cur.fetchall()
        if not pairs:
            return 0
        track_ids = [p["track_id"] for p in pairs]
        item_ids = [p["item_id"] for p in pairs]
        cur.execute(LOCK_CANDIDATE_ITEMS, (item_ids,))
        cur.execute(LOCK_CANDIDATE_TRACKS, (track_ids,))
        cur.execute(
            INSERT_NOTIFICATIONS,
            {"now": now, "max_serial": max_serial, "track_ids": track_ids, "item_ids": item_ids},
        )
        notification_ids = [r["notification_id"] for r in cur.fetchall()]
        if not notification_ids:
            return 0
        cur.execute(NOTIFICATION_MAIL_ROWS, (notification_ids,))
        mail_rows = cur.fetchall()

    try:
        send_mails(track_notification_mails(mail_rows))
    except Exception:
        logger.exception("寄送追蹤通知信失敗，通知已寫入")
    return len(notification_ids)


JOBS: dict[str, JobFunction] = {
    "notify_tracks": notify_tracks,
    "expire_tracks": expire_tracks,
    "overdue_items": overdue_items,
    "start_sessions": start_sessions,
    "end_sessions": end_sessions,
    "expire_sales": expire_sales,
}

# 每個 job 一把鎖：排程與手動觸發同時執行同一個 job 時，後到的等前一次結束
_LOCKS: dict[str, threading.Lock] = {name: threading.Lock() for name in JOBS}


def run_job(job_name: str, now: datetime | None = None) -> int:
    """執行一次 job（同一 job 不會重疊執行），回傳受影響的筆數；job_name 須在 JOBS 中。"""
    with _LOCKS[job_name]:
        return JOBS[job_name](now)
