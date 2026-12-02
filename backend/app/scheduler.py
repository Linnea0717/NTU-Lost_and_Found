"""定時執行排程（api.md 第 9 節）：APScheduler 的 BackgroundScheduler，在背景執行緒執行 jobs.py 的 job。

main.py 的 lifespan 在開啟連線池後 start_scheduler()，關閉連線池前 shutdown_scheduler()。
同一 job 不重疊：max_instances=1 讓前一次未結束時跳過這一次，jobs.run_job 的鎖另外
避免與 Admin 手動觸發同時執行。兩者都只在同一個 process 內有效，後端以單一 uvicorn process
執行；即使多個 process 同時執行，各 job 逐件鎖住物品，資料仍然正確。
"""

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from .jobs import run_job
from .timezone import TAIPEI

logger = logging.getLogger(__name__)

# 每分鐘的第 0 秒執行：場次的開始、結束時間通常是整分，到點後一分鐘內反映在物品狀態
EVERY_MINUTE_JOBS = ("start_sessions", "end_sessions", "expire_sales")

_scheduler: BackgroundScheduler | None = None


def run_scheduled(job_name: str) -> None:
    affected = run_job(job_name)
    if affected:
        logger.info("排程 %s：%d 筆", job_name, affected)


def create_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone=TAIPEI)
    for job_name in EVERY_MINUTE_JOBS:
        scheduler.add_job(
            run_scheduled,
            CronTrigger(second=0, timezone=TAIPEI),
            args=[job_name],
            id=job_name,
            name=job_name,
            max_instances=1,  # 前一次還在執行時，這一次跳過
            coalesce=True,  # 錯過多次（例如電腦休眠）時只補執行一次
            misfire_grace_time=30,
        )
    return scheduler


def start_scheduler() -> None:
    global _scheduler
    _scheduler = create_scheduler()
    _scheduler.start()


def shutdown_scheduler() -> None:
    """等執行中的 job 結束後才返回，之後才能關閉連線池。"""
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=True)
        _scheduler = None
