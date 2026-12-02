"""商品照片的檔案檢查與 R2 物件路徑（api.md 7.3「圖片上傳」）。

檔案類型依檔案開頭的 magic bytes 判斷，不採用前端送來的檔名或 Content-Type；
副檔名由判斷出的類型決定（docs/infra.md）。
"""

from dataclasses import dataclass
from typing import BinaryIO

from .errors import validation_error
from .storage import PhotoStorage

MAX_PHOTO_BYTES = 5 * 1024 * 1024  # 5 MB


@dataclass(frozen=True)
class Photo:
    data: bytes
    extension: str  # jpg、png、webp
    content_type: str


def detect_type(data: bytes) -> tuple[str, str] | None:
    """(副檔名, MIME type)；不是 jpg、png、webp 時為 None。"""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    return None


def read_photo(file: BinaryIO) -> Photo:
    """讀取上傳的檔案；超過 5 MB 或類型不符時 422 VALIDATION_FAILED（欄位 photo）。

    最多讀 MAX_PHOTO_BYTES + 1 bytes，多讀到的 1 byte 代表檔案超過上限。
    """
    data = file.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        raise validation_error("photo", f"檔案大小不可超過 {MAX_PHOTO_BYTES // 1024 // 1024} MB")
    detected = detect_type(data)
    if detected is None:
        raise validation_error("photo", "只接受 jpg、png、webp 圖片")
    extension, content_type = detected
    return Photo(data, extension, content_type)


def photo_key(session_id: str, item_id: str, extension: str) -> str:
    """R2 物件路徑 <session_id>/<item_id>.<副檔名>，對應 selling_item 的複合主鍵。"""
    return f"{session_id}/{item_id}.{extension}"


def own_photo_key(
    storage: PhotoStorage, url: str | None, session_id: str, item_id: str
) -> str | None:
    """photo_url 指向此刊登自己的物件（<session_id>/<item_id>.<副檔名>）時回傳物件路徑，否則 None。

    替換照片後只刪除這種物件；外部網址或其他刊登的物件一律不刪。
    """
    key = storage.key_of(url) if url else None
    if key is None:
        return None
    stem = photo_key(session_id, item_id, "")  # "<session_id>/<item_id>."
    extension = key.removeprefix(stem)
    is_own = key.startswith(stem) and extension.isascii() and extension.isalnum()
    return key if is_own else None
