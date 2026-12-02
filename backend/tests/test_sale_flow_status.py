"""decide_sale_flow_status()：依交易與上架場次推導物品的販售狀態（api.md 第 6 節「物品的販售狀態」）。"""

from datetime import datetime, timedelta

import pytest

from backend.app.item_status import SaleFlowFacts, decide_sale_flow_status
from backend.app.timezone import TAIPEI

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=TAIPEI)
HOUR = timedelta(hours=1)

ONGOING = (NOW - HOUR, NOW + HOUR)
UPCOMING = (NOW + HOUR, NOW + 2 * HOUR)
ENDED = (NOW - 2 * HOUR, NOW - HOUR)

FUTURE_DEADLINE = NOW + timedelta(days=30)
PAST_DEADLINE = NOW - timedelta(days=1)


def decide(f: SaleFlowFacts) -> str:
    return decide_sale_flow_status(f, NOW)


def facts(
    *windows: tuple[datetime, datetime],
    pending_payment: bool = False,
    completed: bool = False,
    preserve_deadline: datetime | None = FUTURE_DEADLINE,
) -> SaleFlowFacts:
    return SaleFlowFacts(
        has_pending_payment=pending_payment,
        has_completed=completed,
        session_windows=windows,
        preserve_deadline=preserve_deadline,
    )


@pytest.mark.parametrize(
    ("windows", "expected"),
    [
        ((ONGOING,), "selling"),
        ((UPCOMING,), "pending_sale"),
        ((ENDED,), "overdue_pending"),
        ((), "overdue_pending"),
        ((ENDED, UPCOMING), "pending_sale"),
        ((UPCOMING, ONGOING, ENDED), "selling"),
    ],
)
def test_status_follows_listed_sessions(
    windows: tuple[tuple[datetime, datetime], ...], expected: str
) -> None:
    assert decide(facts(*windows)) == expected


def test_waiting_disposal_after_preserve_deadline_without_unfinished_session() -> None:
    assert decide(facts(ENDED, preserve_deadline=PAST_DEADLINE)) == "waiting_disposal"
    # 保存期限當下即視為已超過
    assert decide(facts(preserve_deadline=NOW)) == "waiting_disposal"


def test_unfinished_session_wins_over_passed_preserve_deadline() -> None:
    assert decide(facts(ONGOING, preserve_deadline=PAST_DEADLINE)) == "selling"
    assert decide(facts(UPCOMING, preserve_deadline=PAST_DEADLINE)) == "pending_sale"


def test_without_preserve_deadline_stays_overdue_pending() -> None:
    assert decide(facts(ENDED, preserve_deadline=None)) == "overdue_pending"


@pytest.mark.parametrize(
    "windows", [(ONGOING,), (UPCOMING,), (ENDED,), ()], ids=["ongoing", "upcoming", "ended", "none"]
)
def test_active_sale_wins_over_sessions(windows: tuple[tuple[datetime, datetime], ...]) -> None:
    assert decide(facts(*windows, pending_payment=True)) == "pending_payment"
    assert decide(facts(*windows, completed=True)) == "sold"


def test_active_sale_wins_over_passed_preserve_deadline() -> None:
    assert (
        decide(facts(ENDED, pending_payment=True, preserve_deadline=PAST_DEADLINE))
        == "pending_payment"
    )
    assert decide(facts(completed=True, preserve_deadline=PAST_DEADLINE)) == "sold"


def test_session_phase_boundaries() -> None:
    """start_time 起（含）為進行中，end_time 起（含）為已結束。"""
    assert decide(facts((NOW, NOW + HOUR))) == "selling"
    assert decide(facts((NOW - HOUR, NOW))) == "overdue_pending"
