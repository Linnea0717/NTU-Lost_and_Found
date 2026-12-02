"""定時執行排程（api.md 第 9 節）：APScheduler 的 BackgroundScheduler，在背景執行緒執行 jobs.py 的 job。

販售的三個 job 每分鐘執行，物品與追蹤的三個 job 每日執行（DAILY_JOBS）。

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

# 每日執行的 job → 臺北時間的 (時, 分)。物品的 record_time、追蹤的 expires_at 都是整日，
# 午夜執行即可在當天開始時反映；notify_tracks 比對前 24 小時登記的物品，每日一次不遺漏
DAILY_JOBS = {
    "expire_tracks": (0, 0),
    "overdue_items": (0, 0),
    "notify_tracks": (18, 0),
}
# 每日 job 錯過執行時間（例如電腦休眠）後，1 小時內恢復仍補執行
DAILY_MISFIRE_GRACE_SECONDS = 3600

_scheduler: BackgroundScheduler | None = None


def run_scheduled(job_name: str) -> None:
    affected = run_job(job_name)
    if affected:
        logger.info("排程 %s：%d 筆", job_name, affected)


def create_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone=TAIPEI)

    # 函式內定義的函式：兩種排程共用 add_job 的設定，只有觸發時間與補執行的寬限不同
    def add(job_name: str, trigger: CronTrigger, misfire_grace_time: int) -> None:
        scheduler.add_job(
            run_scheduled,
            trigger,
            args=[job_name],
            id=job_name,
            name=job_name,
            max_instances=1,  # 前一次還在執行時，這一次跳過
            coalesce=True,  # 錯過多次（例如電腦休眠）時只補執行一次
            misfire_grace_time=misfire_grace_time,
        )

    for job_name in EVERY_MINUTE_JOBS:
        add(job_name, CronTrigger(second=0, timezone=TAIPEI), 30)
    for job_name, (hour, minute) in DAILY_JOBS.items():
        trigger = CronTrigger(hour=hour, minute=minute, second=0, timezone=TAIPEI)
        add(job_name, trigger, DAILY_MISFIRE_GRACE_SECONDS)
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
