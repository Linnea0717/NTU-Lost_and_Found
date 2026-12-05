"""併行預約展示：多個 Member 同時搶購同一件物品，只有一人成功（api.md 第 6 節 concurrent control）。

對執行中的後端送 HTTP 請求，並直接連 .env 的 DATABASE_URL（須與後端相同，只接受本機）
準備資料與檢查結果：

    uvicorn backend.app.main:app            # 另一個終端機先啟動後端
    python -m backend.scripts.concurrency_demo --buyers 20

情境：
1. 同一場次 N 人同時預約
2. 物品同時上架在兩個場次，N 人分別從兩個場次預約
3. 搶到的人取消後，N 人再搶一次
4. 對照組：不經後端，以兩條 DB 連線依固定順序交錯執行「讀物品狀態 → 寫入交易」，
   比較有無 FOR UPDATE 的結果：沒有 row lock 時第二人也通過狀態檢查，由 partial unique
   index sales_one_active_per_item 擋下 INSERT；有 row lock 時第二人在讀取時就等待，
   讀到 pending_payment 後放棄。兩者 DB 中都只有一筆有效交易（兩道防線）

情境 1–3 先由另一條連線鎖住物品，等後端的請求都停在 FOR UPDATE 後才放行，
確保請求確實同時抵達 DB；每一輪結束後檢查 DB 中該物品恰好一筆有效交易。
場次與物品直接寫入 DB（API 只能建立未開始的場次），執行後刪除；Member 使用固定的
race-demo-NNN 帳號（只存在本機資料庫），第一次執行時註冊，之後沿用，因此可重複執行。
"""

import argparse
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx
import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row

from backend.app.config import get_settings
from backend.app.db import POOL_SIZE
from backend.app.ids import next_id
from backend.app.item_status import change_status
from backend.app.sales import ACTIVE_SALE_INDEX

# 測試資料：總圖一樓服務台保管的雨傘（TYPE18 可販售）
DEMO_AUTHORITY = "USER0049"
DEMO_BUILDING = "BD014"
DEMO_TYPE = "TYPE18"
DEMO_NAME = "併行測試用雨傘"
# 展示用 Member 的密碼；腳本只對本機資料庫執行，帳號不會出現在共用的資料庫
DEMO_PASSWD = "race-demo-password"

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
LOCK_WAIT_TIMEOUT = 10  # 秒

Headers = dict[str, str]  # Authorization header，例如 {"Authorization": "Bearer ..."}


# ---------- 結果 ----------


# @dataclass 依欄位宣告自動產生 __init__；field(default_factory=list) 讓每個物件各有一個新的 list
@dataclass
class Race:
    """一輪搶購：requests 個請求同時預約同一件物品，以及結束後 DB 中的有效交易。"""

    requests: int
    created: int  # 201
    conflicts: int  # 409 ITEM_ALREADY_RESERVED
    unexpected: list[tuple[int, str]]  # 其他回應的 (HTTP 狀態, code)
    lock_waiters: int  # 放行前同時停在 row lock 的請求數
    winner_sale_id: str | None
    winner_headers: Headers | None  # 搶到的 Member 的 Authorization header
    active_sales: list[str]  # 這一輪結束後，DB 中此物品 pending_payment 或 completed 的交易

    @property  # 以 race.passed 取用，不用加括號
    def passed(self) -> bool:
        """恰好一人成功、其餘 409，DB 中恰好一筆有效交易。"""
        return (
            self.created == 1
            and self.conflicts == self.requests - 1
            and not self.unexpected
            and len(self.active_sales) == 1
        )


@dataclass
class ScenarioResult:
    name: str
    item_id: str
    session_ids: list[str]
    races: list[Race] = field(default_factory=list)
    cancelled_sales: int = 0  # 結束時 DB 中此物品 cancelled 的交易筆數
    item_status: str = ""  # 結束時的 item.current_status

    @property
    def passed(self) -> bool:
        """每一輪都通過，且物品最後為 pending_payment。"""
        return all(r.passed for r in self.races) and self.item_status == "pending_payment"


@dataclass
class ControlResult:
    lock: bool
    item_id: str
    second_waited: bool  # 第二個 transaction 是否在 FOR UPDATE 等待
    # inserted：第二人也寫入交易；blocked_by_index：讀到 selling，INSERT 被
    # sales_one_active_per_item 擋下；rejected：讀到 pending_payment 而放棄
    second_outcome: Literal["inserted", "blocked_by_index", "rejected"]
    active_sales: int


# ---------- 測試資料 ----------


def connect(db_url: str) -> psycopg.Connection[Any]:
    return psycopg.connect(db_url, autocommit=True)


def prepare_listing(db_url: str, session_count: int) -> tuple[str, list[str]]:
    """建立一件 selling 的物品，上架在 session_count 個進行中的場次；回傳 (item_id, session_ids)。"""
    # 一個 with 可同時開啟多個資源：連線、transaction（離開時 commit）、回傳 dict 的 cursor
    with connect(db_url) as conn, conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        # 物品編號同後端：ITEM + 類別編號 2 位 + 流水號，例如 TYPE18 → ITEM18xxxxx
        item_id = next_id(cur, "item", "item_id", f"ITEM{DEMO_TYPE.removeprefix('TYPE')}", 5)
        cur.execute(
            """
            INSERT INTO item (item_id, name, type_id, found_time, record_time,
                              found_building_id, authority_id, current_status)
            VALUES (%s, %s, %s, now(), now(), %s, %s, 'claiming')
            RETURNING record_time
            """,
            (item_id, DEMO_NAME, DEMO_TYPE, DEMO_BUILDING, DEMO_AUTHORITY),
        )
        row = cur.fetchone()
        assert row is not None
        change_status(cur, item_id, "claiming", at=row["record_time"])

        session_ids = []
        for _ in range(session_count):
            session_id = next_id(cur, "selling_session", "session_id", "SESSION", 5)
            cur.execute(
                """
                INSERT INTO selling_session (session_id, authority_id, start_time, end_time)
                VALUES (%s, %s, now() - INTERVAL '1 hour', now() + INTERVAL '2 hours')
                """,
                (session_id, DEMO_AUTHORITY),
            )
            cur.execute(
                """
                INSERT INTO selling_item (item_id, session_id, selling_name, price)
                VALUES (%s, %s, %s, 50)
                """,
                (item_id, session_id, DEMO_NAME),
            )
            session_ids.append(session_id)
        change_status(cur, item_id, "selling")
    return item_id, session_ids


def cleanup(db_url: str, item_id: str, session_ids: list[str]) -> None:
    """刪除測試建立的交易、場次（上架紀錄隨之刪除）與物品（狀態歷程隨之刪除）。"""
    with connect(db_url) as conn, conn.transaction():
        conn.execute("DELETE FROM sales WHERE item_id = %s", (item_id,))
        conn.execute("DELETE FROM selling_session WHERE session_id = ANY(%s)", (session_ids,))
        conn.execute("DELETE FROM item WHERE item_id = %s", (item_id,))


def demo_members(http: httpx.Client, count: int) -> list[Headers]:
    """race-demo-001 起的 count 個 Member：登入，帳號不存在時註冊；回傳各自的 Authorization header。"""
    headers = []
    for n in range(1, count + 1):
        # {n:03d}：補零到 3 位，例如 1 → 001
        account = {"email": f"race-demo-{n:03d}@ntu.edu.tw", "passwd": DEMO_PASSWD}
        res = http.post("/api/auth/login", json=account)
        if res.status_code == 401:
            # {**account, ...}：複製 account 的 email、passwd，再加上註冊需要的欄位
            res = http.post(
                "/api/auth/register",
                json={**account, "user_name": f"搶購測試{n:03d}", "phone_number": f"0912345{n:03d}"},
            )
        res.raise_for_status()  # 不是 2xx 時拋出例外，中止腳本
        headers.append({"Authorization": f"Bearer {res.json()['data']['token']}"})
    return headers


# ---------- 搶購 ----------


def lock_waiters(checker: psycopg.Connection[Any]) -> int:
    """目前資料庫中正在等待 lock 的連線數。"""
    row = checker.execute(
        """
        SELECT COUNT(*) FROM pg_stat_activity
        WHERE datname = current_database() AND wait_event_type = 'Lock'
        """
    ).fetchone()
    assert row is not None
    count: int = row[0]
    return count


def wait_until(condition: Callable[[], bool], what: str) -> None:
    """每 0.05 秒呼叫 condition()，直到回傳 True；超過 LOCK_WAIT_TIMEOUT 秒拋出例外。"""
    deadline = time.monotonic() + LOCK_WAIT_TIMEOUT
    while not condition():
        if time.monotonic() > deadline:
            raise RuntimeError(f"{LOCK_WAIT_TIMEOUT} 秒內未達成：{what}")
        time.sleep(0.05)


def active_sales(conn: psycopg.Connection[Any], item_id: str) -> list[str]:
    """物品目前的有效交易（pending_payment 或 completed）。"""
    rows = conn.execute(
        """
        SELECT sale_id FROM sales
        WHERE item_id = %s AND status IN ('pending_payment', 'completed')
        ORDER BY sale_id
        """,
        (item_id,),
    ).fetchall()
    return [r[0] for r in rows]


def post_reserve(http: httpx.Client, headers: Headers, session_id: str, item_id: str) -> httpx.Response:
    return http.post(f"/api/sessions/{session_id}/items/{item_id}/reserve", headers=headers)


def race(
    http: httpx.Client, db_url: str, item_id: str, targets: list[tuple[Headers, str]]
) -> Race:
    """targets 中每個 (Member, 場次) 同時預約 item_id，結束後查 DB 的有效交易。

    blocker 先鎖住物品，等後端的請求都停在 FOR UPDATE 後才 commit 放行。後端的連線池只有
    POOL_SIZE 條連線，超過的請求在後端等待連線，因此同時等 row lock 的最多 POOL_SIZE 個。
    """
    expected_waiters = min(len(targets), POOL_SIZE)
    with (
        connect(db_url) as checker,
        psycopg.connect(db_url) as blocker,
        ThreadPoolExecutor(len(targets)) as pool,
    ):
        blocker.execute("SELECT 1 FROM item WHERE item_id = %s FOR UPDATE", (item_id,))
        # 每個請求交給 pool 的一個 thread 同時送出；future.result() 等該請求的回應
        futures = [
            pool.submit(post_reserve, http, headers, session_id, item_id)
            for headers, session_id in targets
        ]
        try:
            # lambda：每次檢查時才執行的條件
            wait_until(
                lambda: lock_waiters(checker) >= expected_waiters,
                f"{expected_waiters} 個預約請求等待 row lock",
            )
            waiting = lock_waiters(checker)
        finally:
            # 一定釋放鎖（含等待逾時）：等待中的請求依序取得鎖，pool 才能結束
            blocker.commit()
        responses = [f.result() for f in futures]
        active = active_sales(checker, item_id)

    created: list[tuple[str, Headers]] = []  # (sale_id, 搶到的 Member)
    conflicts = 0
    unexpected: list[tuple[int, str]] = []
    # zip：把回應與送出的 (Member, 場次) 一一配對
    for res, (headers, _) in zip(responses, targets):
        if res.status_code == 201:
            created.append((res.json()["data"]["sale_id"], headers))
        elif res.status_code == 409 and res.json().get("code") == "ITEM_ALREADY_RESERVED":
            conflicts += 1
        else:
            unexpected.append((res.status_code, res.json().get("code", "")))
    winner = created[0] if len(created) == 1 else None
    return Race(
        requests=len(targets),
        created=len(created),
        conflicts=conflicts,
        unexpected=unexpected,
        lock_waiters=waiting,
        winner_sale_id=winner[0] if winner else None,
        winner_headers=winner[1] if winner else None,
        active_sales=active,
    )


def load_final_state(db_url: str, result: ScenarioResult) -> None:
    """情境結束時的物品狀態與取消的交易筆數，寫入 result。"""
    with connect(db_url) as conn:
        row = conn.execute(
            """
            SELECT i.current_status,
                   (SELECT COUNT(*) FROM sales AS sa
                    WHERE sa.item_id = i.item_id AND sa.status = 'cancelled') AS cancelled
            FROM item AS i WHERE i.item_id = %s
            """,
            (result.item_id,),
        ).fetchone()
        assert row is not None
        result.item_status, result.cancelled_sales = row


def run_scenario(
    name: str,
    http: httpx.Client,
    db_url: str,
    session_count: int,
    play: Callable[[ScenarioResult], None],
) -> ScenarioResult:
    """準備物品與場次，執行 play（一或多輪 race，結果加入 result.races），查 DB 後清除資料。"""
    item_id, session_ids = prepare_listing(db_url, session_count)
    result = ScenarioResult(name=name, item_id=item_id, session_ids=session_ids)
    try:
        if http.get(f"/api/sessions/{session_ids[0]}").status_code != 200:
            raise RuntimeError("後端查不到剛建立的場次：後端與本腳本連到的資料庫不同")
        play(result)
        load_final_state(db_url, result)
    finally:
        cleanup(db_url, item_id, session_ids)
    return result


def same_session(http: httpx.Client, db_url: str, members: list[Headers]) -> ScenarioResult:
    def play(result: ScenarioResult) -> None:
        session_id = result.session_ids[0]
        result.races.append(race(http, db_url, result.item_id, [(m, session_id) for m in members]))

    return run_scenario(f"同一場次 {len(members)} 人同時預約", http, db_url, 1, play)


def two_sessions(http: httpx.Client, db_url: str, members: list[Headers]) -> ScenarioResult:
    def play(result: ScenarioResult) -> None:
        # 第 i 個 Member 從第 i % 2 個場次預約，兩個場次輪流
        targets = [(m, result.session_ids[i % 2]) for i, m in enumerate(members)]
        result.races.append(race(http, db_url, result.item_id, targets))

    return run_scenario(f"物品上架在兩個場次，{len(members)} 人分別預約", http, db_url, 2, play)


def cancel_then_retry(http: httpx.Client, db_url: str, members: list[Headers]) -> ScenarioResult:
    def play(result: ScenarioResult) -> None:
        targets = [(m, result.session_ids[0]) for m in members]
        first = race(http, db_url, result.item_id, targets)
        result.races.append(first)
        if first.winner_headers is None:
            return
        res = http.post(
            f"/api/me/sales/{first.winner_sale_id}/cancel", headers=first.winner_headers
        )
        res.raise_for_status()  # 取消後物品回到 selling
        result.races.append(race(http, db_url, result.item_id, targets))

    return run_scenario(f"取消後 {len(members)} 人再搶一次", http, db_url, 1, play)


# ---------- 對照組 ----------


def read_status(conn: psycopg.Connection[Any], item_id: str, lock: bool) -> str:
    """讀物品狀態（lock 時加 FOR UPDATE）。conn 不是 autocommit，執行後即在 transaction 內。"""
    query = sql.SQL("SELECT current_status FROM item WHERE item_id = %s {lock}").format(
        lock=sql.SQL("FOR UPDATE") if lock else sql.SQL("")
    )
    row = conn.execute(query, (item_id,)).fetchone()
    assert row is not None
    status: str = row[0]
    return status


def insert_sale(conn: psycopg.Connection[Any], item_id: str, session_id: str, buyer: str) -> None:
    """寫入交易，物品轉為 pending_payment（與後端 sales.reserve() 的寫入相同）。"""
    with conn.cursor(row_factory=dict_row) as cur:
        sale_id = next_id(cur, "sales", "sale_id", "SALE", 5)
        cur.execute(
            """
            INSERT INTO sales (sale_id, item_id, session_id, buyer_user_id, order_time, status)
            VALUES (%s, %s, %s, %s, clock_timestamp(), 'pending_payment')
            """,
            (sale_id, item_id, session_id, buyer),
        )
        change_status(cur, item_id, "pending_payment")


def is_waiting(checker: psycopg.Connection[Any], pid: int) -> bool:
    """連線 pid 是否正在等待 lock。"""
    row = checker.execute(
        "SELECT wait_event_type = 'Lock' FROM pg_stat_activity WHERE pid = %s", (pid,)
    ).fetchone()
    return row is not None and bool(row[0])


def control_race(db_url: str, lock: bool) -> ControlResult:
    """兩個 transaction A、B 依固定順序交錯預約同一件物品（簡化為「讀狀態 → 寫入交易」）：

    1. A 讀物品狀態（selling）
    2. B 讀物品狀態：沒有 FOR UPDATE 時同樣讀到 selling；有 FOR UPDATE 時在此等待
    3. A 寫入交易並 commit
    4. B 讀到的狀態若為 selling 就寫入交易並 commit，否則 rollback

    沒有 row lock 時 B 依舊的狀態通過應用層的檢查（race condition），INSERT 由 partial unique
    index sales_one_active_per_item 擋下；資料庫沒有此 index 時會出現兩筆有效交易。
    """
    item_id, session_ids = prepare_listing(db_url, 1)
    session_id = session_ids[0]
    try:
        with (
            connect(db_url) as checker,
            psycopg.connect(db_url) as a,
            psycopg.connect(db_url) as b,
            ThreadPoolExecutor(1) as pool,
        ):
            buyers = checker.execute(
                "SELECT user_id FROM users WHERE role = 'member' AND status = 'active'"
                " ORDER BY user_id LIMIT 2"
            ).fetchall()
            buyer_a, buyer_b = buyers[0][0], buyers[1][0]

            assert read_status(a, item_id, lock) == "selling"
            # B 在另一個 thread 執行：有 FOR UPDATE 時會停住，直到 A commit
            b_status = pool.submit(read_status, b, item_id, lock)
            second_waited = False
            if lock:
                b_pid = b.info.backend_pid
                wait_until(lambda: is_waiting(checker, b_pid), "第二個 transaction 等待 row lock")
                second_waited = True
            else:
                b_status.result()  # 沒有鎖：B 立刻讀到 selling

            insert_sale(a, item_id, session_id, buyer_a)
            a.commit()

            outcome: Literal["inserted", "blocked_by_index", "rejected"]
            if b_status.result() == "selling":
                try:
                    insert_sale(b, item_id, session_id, buyer_b)
                    b.commit()
                    outcome = "inserted"
                except psycopg.errors.UniqueViolation as exc:
                    if exc.diag.constraint_name != ACTIVE_SALE_INDEX:
                        raise
                    b.rollback()
                    outcome = "blocked_by_index"
            else:
                b.rollback()
                outcome = "rejected"
            count = len(active_sales(checker, item_id))
            return ControlResult(lock, item_id, second_waited, outcome, count)
    finally:
        cleanup(db_url, item_id, session_ids)


# ---------- 輸出 ----------


def print_scenario(index: int, result: ScenarioResult) -> None:
    print(f"情境 {index}：{result.name}（{result.item_id}，場次 {'、'.join(result.session_ids)}）")
    for n, r in enumerate(result.races, 1):
        prefix = f"  第 {n} 輪：" if len(result.races) > 1 else "  "
        others = f"其他 {len(r.unexpected)}" + (f" {r.unexpected}" if r.unexpected else "")
        print(
            f"{prefix}同時等待 row lock {r.lock_waiters} 個；201 成功 {r.created}、"
            f"409 ITEM_ALREADY_RESERVED {r.conflicts}、{others}；"
            f"DB 有效交易 {len(r.active_sales)} 筆 {r.active_sales}"
        )
    cancelled = f"，已取消 {result.cancelled_sales} 筆" if result.cancelled_sales else ""
    print(
        f"  結束時物品狀態 {result.item_status}{cancelled} → {'通過' if result.passed else '失敗'}"
    )


def print_control(result: ControlResult) -> None:
    label = "有 FOR UPDATE" if result.lock else "沒有 FOR UPDATE"
    waited = "等待 A commit 後讀到 pending_payment" if result.second_waited else "與 A 同時讀到 selling"
    second = {
        "inserted": "也寫入交易",
        "blocked_by_index": f"寫入交易時被 {ACTIVE_SALE_INDEX} 擋下並 rollback",
        "rejected": "放棄預約並 rollback",
    }[result.second_outcome]
    print(f"  {label}：B {waited}，{second}；有效交易 {result.active_sales} 筆")


def main() -> None:
    parser = argparse.ArgumentParser(description="併行預約展示：多個 Member 同時搶購同一件物品")
    parser.add_argument("--base-url", default="http://localhost:8000", help="執行中的後端")
    parser.add_argument("--buyers", type=int, default=20, help="每輪同時預約的 Member 數")
    args = parser.parse_args()
    if args.buyers < 2:
        parser.error("--buyers 至少 2")

    # 腳本會寫入並刪除場次、物品與交易，也會註冊展示用帳號，因此只對本機資料庫執行
    db_url = get_settings().database_url
    host = str(conninfo_to_dict(db_url).get("host") or "localhost")
    if host not in LOCAL_HOSTS:
        sys.exit(f"DATABASE_URL 必須指向本機，目前為 {host}")

    with httpx.Client(base_url=args.base_url, timeout=60) as http:
        members = demo_members(http, args.buyers)
        scenarios = [
            same_session(http, db_url, members),
            two_sessions(http, db_url, members),
            cancel_then_retry(http, db_url, members),
        ]
    for i, result in enumerate(scenarios, 1):
        print_scenario(i, result)

    print("情境 4：對照組（兩個 transaction A、B 交錯預約同一件物品）")
    unlocked, locked = control_race(db_url, lock=False), control_race(db_url, lock=True)
    print_control(unlocked)
    print_control(locked)

    # 對照組：沒有 FOR UPDATE 時 B 通過狀態檢查、由 index 擋下；有 FOR UPDATE 時 B 在讀取時等待。
    # 兩者都只有一筆有效交易
    passed = (
        all(r.passed for r in scenarios)
        and unlocked.second_outcome == "blocked_by_index"
        and unlocked.active_sales == 1
        and locked.second_outcome == "rejected"
        and locked.active_sales == 1
    )
    print("全部通過" if passed else "有情境失敗")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
