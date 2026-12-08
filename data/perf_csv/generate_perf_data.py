"""產生效能分析（報告 3.3）用的放大資料：以 data/db_csv 的真實物品為模板，補到 ITEM 共 1,000,000 筆。

用法：python data/perf_csv/generate_perf_data.py
輸出：本資料夾的 06_item.csv、07_item_colors.csv、08_item_status.csv、09_item_reclaimed.csv，
      只含「新增」的列；與 data/db_csv 合併後（先匯入 db_csv，再匯入本資料夾）即為完整測試資料。

規則（參數皆由 db_csv 的真實資料算出，不是寫死的數字）：
  1. 新物品：依各類別的物品數抽類別，再從該類別的真實物品中隨機抽一件當模板。
     沿用模板的品名、描述、地點說明、建築物、樓層、保管單位與顏色。
  2. 時間：拾獲日期在模板前後 60 天內（整天），登記日期與拾獲日期的間隔同模板；
     不得晚於資料集的「現在」（db_csv 中最晚的登記時間），晚於時改為只往前平移。
  3. 狀態歷程與領回紀錄依相同的生命週期規則產生：
     - 登記當下為 claiming。
     - 依類別的領回機率決定是否領回（近半年的領回機率另依真實資料校正）；
       領回延遲從同類別真實領回紀錄的延遲重抽。領回者資料從真實領回紀錄重抽。
     - 未領回者在登記後 max_claim_days + 1 天逾期：販售類先 overdue_pending，保存天數（sell_rule）後
       waiting_disposal，再 1 到 14 天 disposed；待決定類（TYPE23）為 1 到 30 天後 waiting_disposal，
       再 1 到 14 天 disposed；其他類直接 waiting_disposal，再 1 到 30 天 disposed。
     - 轉換時間：由日期自動轉換者（overdue_pending、販售類與其他類的 waiting_disposal）為 00:00（登記時間本身為
       00:00，加整數天）；authority 手動轉換者（TYPE23 的 waiting_disposal、disposed）為 8 到 17 點的隨機時間；
       reclaimed 的時間為登記時間加領回延遲。
     - 任何轉換的時間晚於「現在」者不發生，物品停在前一個狀態。
  4. item_id 為 ITEM3000000 起的流水號（真實資料最大為 ITEM2302636，不會衝突）。
固定亂數種子，重跑結果相同。
"""
import collections
import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

SEED = 20261201
TARGET_ITEMS = 1_000_000
SHIFT_DAYS = 60
FIRST_NEW_ID = 3_000_000
TZ = timezone(timedelta(hours=8))

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "db_csv"


def read(name):
    with open(SRC / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def ts(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S%z")


def fmt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S") + "+0800"


def main():
    rnd = random.Random(SEED)
    types = {r["type_id"]: r for r in read("04_type.csv")}
    preserve = {r["type_id"]: int(r["max_preserve_days"]) for r in read("05_sell_rule.csv")}
    items = read("06_item.csv")
    colors = collections.defaultdict(list)
    for r in read("07_item_colors.csv"):
        colors[r["item_id"]].append(r["color_id"])
    reclaimed = {r["item_id"]: r for r in read("09_item_reclaimed.csv")}
    by_id = {r["item_id"]: r for r in items}

    now = max(ts(r["record_time"]) for r in items)
    day = timedelta(days=1)
    pools = collections.defaultdict(list)
    for r in items:
        pools[r["type_id"]].append(r)
    type_ids = sorted(pools)
    type_w = [len(pools[t]) for t in type_ids]

    # 領回延遲（天）：同類別真實領回紀錄的 reclaimed_time - record_time
    delays = collections.defaultdict(list)
    for iid, r in reclaimed.items():
        it = by_id[iid]
        delays[it["type_id"]].append((ts(r["reclaimed_time"]) - ts(it["record_time"])).total_seconds())
    claimants = list(reclaimed.values())

    # 領回機率：登記超過半年（招領期已過）的真實物品中，各類別的領回比例
    old = [r for r in items if (now - ts(r["record_time"])) > timedelta(days=183)]
    n_old = collections.Counter(r["type_id"] for r in old)
    n_old_rc = collections.Counter(r["type_id"] for r in old if r["item_id"] in reclaimed)
    p_type = {t: n_old_rc[t] / n_old[t] if n_old[t] else 0.0 for t in type_ids}

    # 近半年的領回比例比 p_type 低（真實資料）：以倍率 s 校正，使「考慮領回延遲後」的比例與真實資料一致
    recent = [r for r in items if (now - ts(r["record_time"])) <= timedelta(days=183)]
    observed = sum(1 for r in recent if r["item_id"] in reclaimed) / len(recent)
    expected = 0.0
    for r in recent:
        age = (now - ts(r["record_time"])).total_seconds()
        d = delays[r["type_id"]]
        expected += p_type[r["type_id"]] * (sum(1 for x in d if x <= age) / len(d))
    expected /= len(recent)
    scale = observed / expected
    print(f"現在={now}  近半年物品={len(recent)}  真實領回比例={observed:.3f}  校正倍率={scale:.3f}")

    out = {
        "06_item.csv": ["item_id", "name", "type_id", "description", "found_time", "record_time",
                        "found_building_id", "found_floor", "location_description", "authority_id", "current_status"],
        "07_item_colors.csv": ["item_id", "color_id"],
        "08_item_status.csv": ["item_id", "last_update_time", "status"],
        "09_item_reclaimed.csv": ["item_id", "claimant_user_id", "claimant_student_id", "claimant_name",
                                  "claimant_phone_number", "claimant_id_last4", "reclaimed_time"],
    }
    files = {n: open(HERE / n, "w", encoding="utf-8", newline="") for n in out}
    w = {n: csv.writer(files[n], lineterminator="\r\n") for n in out}
    for n, header in out.items():
        w[n].writerow(header)

    def tod(dt):
        """某日的隨機時間（8 到 17 點），用於 authority 手動轉換的時間（TYPE23 的 waiting_disposal、disposed）。"""
        return dt.replace(hour=rnd.randint(8, 17), minute=rnd.randint(0, 59))

    n_new = TARGET_ITEMS - len(items)
    stat = collections.Counter()
    n_colors = n_status = n_reclaimed = 0
    for i in range(n_new):
        tid = rnd.choices(type_ids, weights=type_w)[0]
        tpl = rnd.choice(pools[tid])
        t_found, t_rec = ts(tpl["found_time"]), ts(tpl["record_time"])
        max_fwd = min(SHIFT_DAYS, (now - t_rec) // day)
        shift = rnd.randint(-SHIFT_DAYS, max_fwd) * day
        found, rec = t_found + shift, t_rec + shift
        iid = f"ITEM{FIRST_NEW_ID + i}"
        action = types[tid]["overdue_action"]

        hist = [(rec, "claiming")]
        rc_row = None
        age = (now - rec).total_seconds()
        p = p_type[tid] * (scale if (now - rec) <= timedelta(days=183) else 1.0)
        if rnd.random() < p:
            dl = rnd.choice(delays[tid])
            if dl <= age:
                t_rc = (rec + timedelta(seconds=dl)).replace(second=0)
                hist.append((t_rc, "reclaimed"))
                c = rnd.choice(claimants)
                rc_row = [iid, c["claimant_user_id"], c["claimant_student_id"], c["claimant_name"],
                          c["claimant_phone_number"], c["claimant_id_last4"], fmt(t_rc)]
        if rc_row is None:
            overdue = rec + (int(types[tid]["max_claim_days"]) + 1) * day
            if overdue <= now:
                if action == "sell":
                    hist.append((overdue, "overdue_pending"))
                    wait = overdue + preserve[tid] * day
                    if wait <= now:
                        hist.append((wait, "waiting_disposal"))
                        disp = tod(wait + rnd.randint(1, 14) * day)
                        if disp <= now:
                            hist.append((disp, "disposed"))
                elif action == "pending":
                    hist.append((overdue, "overdue_pending"))
                    wait = tod(overdue + rnd.randint(1, 30) * day)
                    if wait <= now:
                        hist.append((wait, "waiting_disposal"))
                        disp = tod(wait + rnd.randint(1, 14) * day)
                        if disp <= now:
                            hist.append((disp, "disposed"))
                else:
                    hist.append((overdue, "waiting_disposal"))
                    disp = tod(overdue + rnd.randint(1, 30) * day)
                    if disp <= now:
                        hist.append((disp, "disposed"))

        final = hist[-1][1]
        stat[final] += 1
        w["06_item.csv"].writerow([iid, tpl["name"], tid, tpl["description"], fmt(found), fmt(rec),
                                   tpl["found_building_id"], tpl["found_floor"], tpl["location_description"],
                                   tpl["authority_id"], final])
        for cid in colors.get(tpl["item_id"], ()):
            w["07_item_colors.csv"].writerow([iid, cid])
            n_colors += 1
        for t, s in hist:
            w["08_item_status.csv"].writerow([iid, fmt(t), s])
            n_status += 1
        if rc_row:
            w["09_item_reclaimed.csv"].writerow(rc_row)
            n_reclaimed += 1
    for f in files.values():
        f.close()

    print(f"新增 ITEM {n_new:,}  ITEM_COLORS {n_colors:,}  ITEM_STATUS {n_status:,}  ITEM_RECLAIMED {n_reclaimed:,}")
    print("新增物品的最終狀態：", {k: f"{v:,} ({v / n_new:.1%})" for k, v in stat.most_common()})
    real = collections.Counter(r["current_status"] for r in items)
    print("真實資料的最終狀態：", {k: f"{v:,} ({v / len(items):.1%})" for k, v in real.most_common()})


if __name__ == "__main__":
    main()
