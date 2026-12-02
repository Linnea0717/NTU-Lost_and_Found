"""設定：從 repo 根目錄的 .env 讀取（環境變數優先）。"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# 本檔在 <repo>/backend/app/config.py，往上兩層是 repo 根目錄
REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """欄位名稱對應大寫的環境變數，例如 database_url ← DATABASE_URL。"""

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    # local 時，排程手動觸發可指定假設的目前時間（api.md 8.4）
    app_env: str = "local"
    database_url: str
    # 後端啟動時是否自動執行排程（scheduler.py）；整合測試設為 false
    scheduler_enabled: bool = True

    # 之後的 ticket 才會用到；未設定時為 None
    mongodb_uri: str | None = None
    mongodb_db: str = "lost_and_found"
    r2_account_id: str | None = None
    r2_access_key_id: str | None = None
    r2_secret_access_key: str | None = None
    r2_bucket: str | None = None
    r2_public_base_url: str | None = None
    # 寄信（mailer.py）：SMTP_HOST 未設定時不寄信，只寫 log；SMTP_FROM 未設定時以 SMTP_USER 寄出
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_starttls: bool = True
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    # 以下兩個密鑰在後端啟動時檢查，未設定則無法啟動（main.py）
    jwt_secret: str | None = None
    claim_code_secret: str | None = None


# @lru_cache 讓 Settings 只建立一次，之後呼叫都回傳同一個物件
@lru_cache
def get_settings() -> Settings:
    return Settings()  # database_url 由 .env 提供，缺少時啟動即失敗
