"""臺北時間。

DB 連線已設為 Asia/Taipei（db.py），timestamptz 會以 +08:00 回傳。
request 中不含時區的時間（例如 datetime-local 的 2026-11-24T18:00）視為臺北時間：
在 pydantic model 中以 TaipeiDatetime 取代 datetime 即可。
"""

from datetime import datetime, timedelta, timezone
from typing import Annotated

from pydantic import AfterValidator

# 臺灣沒有日光節約時間，用固定 +08:00 即可，不需 tzdata
TAIPEI = timezone(timedelta(hours=8), "Asia/Taipei")


def assume_taipei(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=TAIPEI)
    return value


TaipeiDatetime = Annotated[datetime, AfterValidator(assume_taipei)]
