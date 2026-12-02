"""商品照片的物件儲存：Cloudflare R2（S3 相容 API，boto3）。

endpoint 以 Depends(get_photo_storage) 取得 PhotoStorage；測試以 app.dependency_overrides
換成記憶體內的假儲存，不連 R2。R2 金鑰只在這裡使用，錯誤訊息與回應都不包含金鑰或例外內容。
"""

from functools import lru_cache
from typing import TYPE_CHECKING, Protocol

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from .config import get_settings
from .errors import ApiError

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client


class StorageError(Exception):
    """上傳或刪除失敗（網路、權限、R2 服務錯誤）。"""


class PhotoStorage(Protocol):
    def upload(self, key: str, data: bytes, content_type: str) -> str:
        """上傳（同路徑時覆寫），回傳公開網址；失敗時 raise StorageError。"""
        ...

    def delete(self, key: str) -> None:
        """刪除物件（不存在時不算錯誤）；失敗時 raise StorageError。"""
        ...

    def key_of(self, url: str) -> str | None:
        """公開網址 → 物件路徑；不是此 bucket 的網址時為 None。"""
        ...


class R2Storage:
    def __init__(
        self,
        account_id: str,
        access_key_id: str,
        secret_access_key: str,
        bucket: str,
        public_base_url: str,
    ) -> None:
        self._bucket = bucket
        self._public_base_url = public_base_url.rstrip("/")
        self._client: S3Client = boto3.client(
            "s3",
            endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
            region_name="auto",
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            # 上傳時 DB 仍鎖著場次，逾時不宜過長
            config=Config(connect_timeout=5, read_timeout=20, retries={"max_attempts": 2}),
        )

    def upload(self, key: str, data: bytes, content_type: str) -> str:
        try:
            self._client.put_object(
                Bucket=self._bucket, Key=key, Body=data, ContentType=content_type
            )
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(f"upload {key} failed") from exc
        return f"{self._public_base_url}/{key}"

    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(f"delete {key} failed") from exc

    def key_of(self, url: str) -> str | None:
        prefix = f"{self._public_base_url}/"
        return url.removeprefix(prefix) if url.startswith(prefix) else None


@lru_cache
def _r2_storage(
    account_id: str, access_key_id: str, secret_access_key: str, bucket: str, public_base_url: str
) -> R2Storage:
    return R2Storage(account_id, access_key_id, secret_access_key, bucket, public_base_url)


def get_photo_storage() -> PhotoStorage:
    """FastAPI 依賴：以 .env 的 R2_* 建立（同一組設定只建立一次）；未設定時 503。"""
    s = get_settings()
    if not (
        s.r2_account_id
        and s.r2_access_key_id
        and s.r2_secret_access_key
        and s.r2_bucket
        and s.r2_public_base_url
    ):
        raise ApiError(503, "PHOTO_STORAGE_UNAVAILABLE", "照片儲存服務未設定，請聯絡管理員")
    return _r2_storage(
        s.r2_account_id,
        s.r2_access_key_id,
        s.r2_secret_access_key,
        s.r2_bucket,
        s.r2_public_base_url,
    )
