"""顏色名稱與 color_id 的轉換：API 以名稱收送，資料表存 color_id（decisions.md 2026-12-02）。"""

from psycopg import Cursor
from psycopg.rows import DictRow

from .errors import FieldErrors


def resolve_color_ids(cur: Cursor[DictRow], names: list[str], errors: FieldErrors) -> list[str]:
    """把顏色名稱轉成 color_id（去除重複，保留順序）。

    查不到的名稱記入 errors["colors"]，由呼叫端與其他欄位的錯誤一起回 422。
    """
    # dict.fromkeys 去除重複並保留順序
    unique = list(dict.fromkeys(names))
    # color.color_name 為 UNIQUE，每個名稱至多對應一個 color_id
    cur.execute(
        "SELECT color_name, color_id FROM color WHERE color_name = ANY(%s)",
        (unique,),
    )
    found = {r["color_name"]: r["color_id"] for r in cur.fetchall()}
    unknown = [name for name in unique if name not in found]
    if unknown:
        errors["colors"] = [f"找不到顏色：{'、'.join(unknown)}"]
    return [found[name] for name in unique if name in found]
