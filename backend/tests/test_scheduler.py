"""排程框架：jobs.run_job 讓同一 job 不重疊執行，scheduler 每分鐘執行三個販售排程（api.md 第 9 節）。"""

import threading
import time
from datetime import datetime

import pytest

from backend.app import jobs
from backend.app.scheduler import EVERY_MINUTE_JOBS, create_scheduler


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


def test_scheduler_runs_sale_jobs_every_minute_without_overlap() -> None:
    scheduler = create_scheduler()
    scheduled = {job.id: job for job in scheduler.get_jobs()}

    assert set(scheduled) == set(EVERY_MINUTE_JOBS) == {
        "start_sessions", "end_sessions", "expire_sales",
    }  # fmt: skip
    assert set(EVERY_MINUTE_JOBS) <= set(jobs.JOBS)
    for job_name, job in scheduled.items():
        assert job.args == (job_name,)
        assert job.max_instances == 1
        assert str(job.trigger).startswith("cron[") and "second='0'" in str(job.trigger)
