"""decide_overdue_status()：招領中的物品超過 claim_deadline 後的狀態（api.md 第 9 節 overdue_items）。

保存期限是否已過不影響此步驟：sell、pending 一律先轉 overdue_pending，
已超過保存期限時再由 derive_sale_flow_status() 轉 waiting_disposal（整合測試 test_jobs.py）。
"""

import pytest

from backend.app.item_status import decide_overdue_status


@pytest.mark.parametrize("action", ["sell", "pending"])
def test_sell_and_pending_become_overdue_pending(action: str) -> None:
    assert decide_overdue_status(action) == "overdue_pending"


@pytest.mark.parametrize("action", ["discard", "donate", "return_to_bank", "send_to_police"])
def test_other_actions_wait_for_disposal(action: str) -> None:
    assert decide_overdue_status(action) == "waiting_disposal"
