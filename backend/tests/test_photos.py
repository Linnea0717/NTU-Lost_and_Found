"""商品照片的檔案檢查與物件路徑（api.md 7.3「圖片上傳」）。"""

import io

import pytest

from backend.app.errors import ApiError
from backend.app.photos import MAX_PHOTO_BYTES, photo_key, read_photo

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 16
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 16


@pytest.mark.parametrize(
    ("data", "extension", "content_type"),
    [(JPEG, "jpg", "image/jpeg"), (PNG, "png", "image/png"), (WEBP, "webp", "image/webp")],
)
def test_type_is_decided_by_file_content(data: bytes, extension: str, content_type: str) -> None:
    photo = read_photo(io.BytesIO(data))
    assert (photo.data, photo.extension, photo.content_type) == (data, extension, content_type)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"GIF89a" + b"\x00" * 16,
        b"%PDF-1.7\n",
        b"RIFF\x24\x00\x00\x00WAVEfmt ",  # RIFF 但不是 WebP
        b"just some text",
    ],
)
def test_rejects_other_types(data: bytes) -> None:
    with pytest.raises(ApiError) as exc:
        read_photo(io.BytesIO(data))
    assert exc.value.status == 422
    assert exc.value.code == "VALIDATION_FAILED"
    assert exc.value.errors == {"photo": ["只接受 jpg、png、webp 圖片"]}


def test_size_limit_is_5_mb() -> None:
    at_limit = JPEG + b"\x00" * (MAX_PHOTO_BYTES - len(JPEG))
    assert MAX_PHOTO_BYTES == 5 * 1024 * 1024
    assert len(read_photo(io.BytesIO(at_limit)).data) == MAX_PHOTO_BYTES

    with pytest.raises(ApiError) as exc:
        read_photo(io.BytesIO(at_limit + b"\x00"))
    assert exc.value.status == 422
    assert exc.value.errors == {"photo": ["檔案大小不可超過 5 MB"]}


def test_object_key_is_session_folder_and_item_file() -> None:
    assert photo_key("SESSION49001", "ITEM1201291", "webp") == "SESSION49001/ITEM1201291.webp"
