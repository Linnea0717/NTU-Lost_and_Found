"""排程框架：jobs.run_job 讓同一 job 不重疊執行；scheduler 每分鐘執行三個販售排程，
每日執行物品與追蹤的三個排程（api.md 第 9 節）。"""

import threading
import time
from datetime import datetime, timedelta

import pytest

from backend.app import jobs
from backend.app.timezone import TAIPEI
from backend.app.scheduler import DAILY_JOBS, EVERY_MINUTE_JOBS, create_scheduler


def test_same_job_never_runs_concurrently(monkeypatch: pytest.MonkeyPatch) -> None:
    """排程與手動觸發同時執行同一 job：後到的等前一次結束，同時執行的數量最多 1。"""
    running = 0
    peak = 0
    guard = threading.Lock()

    def slow_job(now: datetime | None) -> int:
        nonlocal running, peak
        with guard:
            running += 1
            peak = max(peak, running)
        time.sleep(0.05)
        with guard:
            running -= 1
        return 1

    monkeypatch.setitem(jobs.JOBS, "slow_job", slow_job)
    monkeypatch.setitem(jobs._LOCKS, "slow_job", threading.Lock())

    results: list[int] = []
    threads = [
        threading.Thread(target=lambda: results.append(jobs.run_job("slow_job")))
        for _ in range(4)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert results == [1, 1, 1, 1]
    assert peak == 1


def test_every_job_is_scheduled_once_without_overlap() -> None:
    scheduled = {job.id: job for job in create_scheduler().get_jobs()}

    assert set(scheduled) == set(jobs.JOBS)
    assert set(EVERY_MINUTE_JOBS).isdisjoint(DAILY_JOBS)
    for job_name, job in scheduled.items():
        assert job.args == (job_name,)
        assert job.max_instances == 1


def test_sale_jobs_run_every_minute() -> None:
    scheduled = {job.id: job for job in create_scheduler().get_jobs()}

    assert set(EVERY_MINUTE_JOBS) == {"start_sessions", "end_sessions", "expire_sales"}
    for job_name in EVERY_MINUTE_JOBS:
        trigger = str(scheduled[job_name].trigger)
        assert trigger.startswith("cron[") and "second='0'" in trigger
        assert "hour=" not in trigger and "minute=" not in trigger


def test_item_and_track_jobs_run_daily_in_taipei_time() -> None:
    scheduled = {job.id: job for job in create_scheduler().get_jobs()}
    start = datetime(2026, 12, 2, 12, 0, tzinfo=TAIPEI)

    expected = {
        "expire_tracks": datetime(2026, 12, 3, 0, 0, tzinfo=TAIPEI),
        "overdue_items": datetime(2026, 12, 3, 0, 0, tzinfo=TAIPEI),
        "notify_tracks": datetime(2026, 12, 2, 18, 0, tzinfo=TAIPEI),
    }
    assert set(DAILY_JOBS) == set(expected)
    for job_name, first_run in expected.items():
        trigger = scheduled[job_name].trigger
        assert trigger.get_next_fire_time(None, start) == first_run
        assert trigger.get_next_fire_time(first_run, first_run + timedelta(seconds=1)) == (
            first_run + timedelta(days=1)
        )
