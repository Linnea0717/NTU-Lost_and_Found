"""change_status()：同一 transaction 內 INSERT item_status 並 UPDATE item.current_status。

直接以 db.transaction() 呼叫（client fixture 已開啟連線池），測試後把物品還原，
避免影響其他測試檔的狀態筆數。
"""

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app import db
from backend.app.item_status import change_status

ITEM_ID = "ITEM0903316"  # USER0001 保管、claiming，只有一筆 item_status


def history(test_db: psycopg.Connection[Any]) -> list[tuple[datetime, str]]:
    rows = test_db.execute(
        "SELECT last_update_time, status FROM item_status WHERE item_id = %s"
        " ORDER BY last_update_time",
        (ITEM_ID,),
    ).fetchall()
    return [(r[0], r[1]) for r in rows]


def current_status(test_db: psycopg.Connection[Any]) -> str:
    row = test_db.execute(
        "SELECT current_status FROM item WHERE item_id = %s", (ITEM_ID,)
    ).fetchone()
    assert row is not None
    status: str = row[0]
    return status


@pytest.fixture
def restore_item(client: TestClient, test_db: psycopg.Connection[Any]) -> Iterator[None]:
    before = history(test_db)
    yield
    test_db.execute(
        "DELETE FROM item_status WHERE item_id = %s AND last_update_time > %s",
        (ITEM_ID, before[-1][0]),
    )
    test_db.execute(
        "UPDATE item SET current_status = %s WHERE item_id = %s", (before[-1][1], ITEM_ID)
    )


def test_change_status_records_history_and_current_status(
    restore_item: None, test_db: psycopg.Connection[Any]
) -> None:
    before = history(test_db)
    with db.transaction() as cur:
        change_status(cur, ITEM_ID, "overdue_pending")
        change_status(cur, ITEM_ID, "waiting_disposal")

    after = history(test_db)
    assert after[: len(before)] == before
    assert [s for _, s in after[len(before) :]] == ["overdue_pending", "waiting_disposal"]
    assert current_status(test_db) == "waiting_disposal"


def test_change_status_uses_given_time(
    restore_item: None, test_db: psycopg.Connection[Any]
) -> None:
    at = datetime.fromisoformat("2027-01-01T00:00:00+08:00")
    with db.transaction() as cur:
        change_status(cur, ITEM_ID, "overdue_pending", at=at)
    assert history(test_db)[-1] == (at, "overdue_pending")


def test_given_time_never_goes_before_last_history(
    restore_item: None, test_db: psycopg.Connection[Any]
) -> None:
    """at 早於最後一筆歷程（排程以過去的假設時間執行）、或兩次變更用同一個 at：
    記在最後一筆之後 1 微秒，歷程維持時間順序，也不撞 PK (item_id, last_update_time)。"""
    last_time, _ = history(test_db)[-1]
    with db.transaction() as cur:
        change_status(cur, ITEM_ID, "overdue_pending", at=last_time - timedelta(days=1))
        change_status(cur, ITEM_ID, "waiting_disposal", at=last_time - timedelta(days=1))

    assert history(test_db)[-2:] == [
        (last_time + timedelta(microseconds=1), "overdue_pending"),
        (last_time + timedelta(microseconds=2), "waiting_disposal"),
    ]
    assert current_status(test_db) == "waiting_disposal"


def test_rollback_after_change_status_writes_neither(
    restore_item: None, test_db: psycopg.Connection[Any]
) -> None:
    before = history(test_db)
    with pytest.raises(RuntimeError):
        with db.transaction() as cur:
            change_status(cur, ITEM_ID, "overdue_pending")
            raise RuntimeError("後續步驟失敗")

    assert history(test_db) == before
    assert current_status(test_db) == "claiming"


def test_failed_history_insert_rolls_back_earlier_update(
    restore_item: None, test_db: psycopg.Connection[Any]
) -> None:
    """第二次變更違反 item_status.status 的 CHECK：第一次的變更也不寫入。"""
    before = history(test_db)
    with pytest.raises(psycopg.errors.CheckViolation):
        with db.transaction() as cur:
            change_status(cur, ITEM_ID, "overdue_pending")
            change_status(cur, ITEM_ID, "lost")  # type: ignore[arg-type]

    assert history(test_db) == before
    assert current_status(test_db) == "claiming"
