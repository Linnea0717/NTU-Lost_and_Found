"""整合測試：連本機 Docker 的 PostgreSQL（docker-compose.yml）。

TEST_DATABASE_URL 由環境變數或 repo 的 .env 提供，未設定時整個目錄的測試跳過。
每次執行 pytest 時，從匯入後的範本資料庫 lostfound_seed 重新複製一份，
資料回到匯入 data/db_csv/ 後的狀態（整個 pytest 執行只重建一次）。
"""

import os
from collections.abc import Iterator

import psycopg
import pytest
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from backend.app.config import REPO_ROOT, get_settings
from backend.app.main import create_app

SEED_DATABASE = "lostfound_seed"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def get_test_database_url() -> str | None:
    return os.environ.get("TEST_DATABASE_URL") or dotenv_values(REPO_ROOT / ".env").get(
        "TEST_DATABASE_URL"
    )


def check_is_local_test_database(url: str) -> str:
    """確認 url 指向本機的測試資料庫，回傳資料庫名稱；否則中止 pytest，避免誤刪雲端資料庫。"""
    info = conninfo_to_dict(url)
    # 連線字串可用 host 或 hostaddr 指定主機，兩者都必須是本機
    for key in ("host", "hostaddr"):
        value = str(info.get(key) or "localhost")
        if value not in LOCAL_HOSTS:
            raise pytest.UsageError(f"TEST_DATABASE_URL 必須指向本機，目前 {key} 為 {value}")
    dbname = str(info.get("dbname") or "")
    if dbname in {"", "postgres", SEED_DATABASE}:
        raise pytest.UsageError(f"TEST_DATABASE_URL 不能使用資料庫「{dbname}」")
    return dbname


def recreate_from_seed(url: str) -> None:
    """DROP 測試資料庫後，以 lostfound_seed 為範本重建。"""
    dbname = check_is_local_test_database(url)
    with psycopg.connect(make_conninfo(url, dbname="postgres"), autocommit=True) as conn:
        conn.execute(
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(dbname))
        )
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(
                sql.Identifier(dbname), sql.Identifier(SEED_DATABASE)
            )
        )


# fixture：測試函式的參數名稱 client 對應這個函式，pytest 會自動呼叫並傳入。
# scope="session" 表示整個 pytest 執行只建立一次，所有整合測試共用。
# yield 之前是準備，yield 的值交給測試使用，全部測試結束後執行 yield 之後的清理。
@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
    """連到測試資料庫的 app；with TestClient(...) 會執行 lifespan，開啟真的連線池。"""
    url = get_test_database_url()
    if not url:
        pytest.skip("未設定 TEST_DATABASE_URL")
    recreate_from_seed(url)

    # MonkeyPatch 暫時把 DATABASE_URL 換成測試資料庫，離開 with 時自動還原
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATABASE_URL", url)  # 環境變數優先於 .env
        mp.setenv("APP_ENV", "local")  # 排程手動觸發可指定 now（test_jobs.py）
        # 不自動執行排程：排程每分鐘改動整個資料庫，會讓其他測試的結果不固定
        mp.setenv("SCHEDULER_ENABLED", "false")
        mp.setenv("JWT_SECRET", "integration-test-secret-at-least-32-bytes")
        mp.setenv("CLAIM_CODE_SECRET", "integration-test-claim-code-secret-32b")
        # 不寫入 .env 的 MongoDB（正式資料）；行為紀錄的測試另以假的 collection 擷取（test_events.py）
        mp.setenv("MONGODB_URI", "")
        get_settings.cache_clear()  # 讓設定重新讀取
        with TestClient(create_app()) as test_client:
            yield test_client
    get_settings.cache_clear()


@pytest.fixture(scope="session")
def test_db(client: TestClient) -> Iterator[psycopg.Connection[tuple[object, ...]]]:
    """直接連測試資料庫，供測試準備資料（例如設定已知密碼）；依賴 client 確保資料庫已重建。"""
    url = get_test_database_url()
    assert url
    with psycopg.connect(url, autocommit=True) as conn:
        yield conn
