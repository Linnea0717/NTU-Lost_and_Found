"""decide_overdue_status()：招領中的物品超過 claim_deadline 後的狀態（api.md 第 9 節 overdue_items）。"""

from datetime import datetime, timedelta

import pytest

from backend.app.item_status import decide_overdue_status
from backend.app.timezone import TAIPEI

NOW = datetime(2026, 12, 2, 0, 0, tzinfo=TAIPEI)
FUTURE_DEADLINE = NOW + timedelta(days=30)


@pytest.mark.parametrize("action", ["sell", "pending"])
def test_sell_and_pending_wait_for_preserve_deadline(action: str) -> None:
    assert decide_overdue_status(action, FUTURE_DEADLINE, NOW) == "overdue_pending"


@pytest.mark.parametrize("action", ["sell", "pending"])
def test_sell_and_pending_past_preserve_deadline_wait_for_disposal(action: str) -> None:
    # 保存期限與現在相同即算超過，與 decide_sale_flow_status 的邊界一致
    assert decide_overdue_status(action, NOW, NOW) == "waiting_disposal"


def test_without_sell_rule_keeps_overdue_pending() -> None:
    assert decide_overdue_status("sell", None, NOW) == "overdue_pending"


@pytest.mark.parametrize("action", ["discard", "donate", "return_to_bank", "send_to_police"])
def test_other_actions_wait_for_disposal(action: str) -> None:
    assert decide_overdue_status(action, FUTURE_DEADLINE, NOW) == "waiting_disposal"
    assert decide_overdue_status(action, None, NOW) == "waiting_disposal"
