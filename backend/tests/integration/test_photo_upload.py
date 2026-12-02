"""商品照片上傳（api.md 7.3 PUT /api/authority/sessions/{session_id}/items/{item_id}/photo）。

不連 R2：以 dependency_overrides 把 get_photo_storage 換成記憶體內的 FakeStorage。
場次、物品與帳號的準備沿用 test_authority_sessions 的 helper。
"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.storage import StorageError, get_photo_storage

from .test_auth import bearer, register
from .test_authority_sessions import (  # noqa: F401  fixture 須匯入才能使用
    STARTED_SESSION,
    SEED_SELLING_ITEM,
    Created,
    assert_error,
    create_item,
    create_session,
    created,
    list_item,
    neighbor,
    owner,
)

BASE_URL = "https://photos.test"
SECRET = "r2-secret-access-key-must-not-leak"

JPEG = b"\xff\xd8\xff\xe0" + b"jpeg-body"
PNG = b"\x89PNG\r\n\x1a\n" + b"png-body"
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"webp-body"


@dataclass
class FakeStorage:
    objects: dict[str, tuple[bytes, str]] = field(default_factory=dict)
    deleted: list[str] = field(default_factory=list)
    fail_upload: bool = False
    fail_delete: bool = False

    def upload(self, key: str, data: bytes, content_type: str) -> str:
        if self.fail_upload:
            raise StorageError(f"SignatureDoesNotMatch for key {SECRET}")
        self.objects[key] = (data, content_type)
        return f"{BASE_URL}/{key}"

    def delete(self, key: str) -> None:
        if self.fail_delete:
            raise StorageError(f"delete failed {SECRET}")
        self.deleted.append(key)
        self.objects.pop(key, None)

    def key_of(self, url: str) -> str | None:
        prefix = f"{BASE_URL}/"
        return url.removeprefix(prefix) if url.startswith(prefix) else None


@pytest.fixture
def storage(client: TestClient) -> Iterator[FakeStorage]:
    fake = FakeStorage()
    app: Any = client.app
    app.dependency_overrides[get_photo_storage] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_photo_storage, None)


@pytest.fixture
def listing(client: TestClient, owner: dict[str, str], created: Created) -> tuple[str, str]:
    """未開始場次中的一件上架商品 (session_id, item_id)。"""
    session_id = create_session(client, owner, created)["session_id"]
    item_id = create_item(client, owner, created)
    assert list_item(client, owner, session_id, item_id).status_code == 201
    return session_id, item_id


def put_photo(
    client: TestClient,
    headers: dict[str, str],
    session_id: str,
    item_id: str,
    data: bytes,
    filename: str = "photo.jpg",
    content_type: str = "image/jpeg",
) -> Any:
    return client.put(
        f"/api/authority/sessions/{session_id}/items/{item_id}/photo",
        headers=headers,
        files={"photo": (filename, data, content_type)},
    )


def photo_url(test_db: psycopg.Connection[Any], session_id: str, item_id: str) -> str | None:
    row = test_db.execute(
        "SELECT photo_url FROM selling_item WHERE session_id = %s AND item_id = %s",
        (session_id, item_id),
    ).fetchone()
    assert row is not None
    url: str | None = row[0]
    return url


def set_photo_url(
    test_db: psycopg.Connection[Any], session_id: str, item_id: str, url: str | None
) -> None:
    test_db.execute(
        "UPDATE selling_item SET photo_url = %s WHERE session_id = %s AND item_id = %s",
        (url, session_id, item_id),
    )


# ---------- 上傳與替換 ----------


def test_upload_sets_photo_url_and_shows_on_public_session(
    client: TestClient,
    owner: dict[str, str],
    storage: FakeStorage,
    listing: tuple[str, str],
    test_db: psycopg.Connection[Any],
) -> None:
    session_id, item_id = listing
    res = put_photo(client, owner, session_id, item_id, JPEG)
    assert res.status_code == 200, res.json()

    key = f"{session_id}/{item_id}.jpg"
    url = f"{BASE_URL}/{key}"
    data = res.json()["data"]
    assert (data["session_id"], data["item_id"], data["photo_url"]) == (session_id, item_id, url)
    assert storage.objects == {key: (JPEG, "image/jpeg")}
    assert photo_url(test_db, session_id, item_id) == url

    public = client.get(f"/api/sessions/{session_id}").json()["data"]
    assert [i["photo_url"] for i in public["items"] if i["item_id"] == item_id] == [url]


def test_type_comes_from_content_not_filename(
    client: TestClient, owner: dict[str, str], storage: FakeStorage, listing: tuple[str, str]
) -> None:
    session_id, item_id = listing
    res = put_photo(client, owner, session_id, item_id, WEBP, "photo.jpg", "image/jpeg")
    assert res.status_code == 200, res.json()
    assert res.json()["data"]["photo_url"] == f"{BASE_URL}/{session_id}/{item_id}.webp"
    assert storage.objects[f"{session_id}/{item_id}.webp"] == (WEBP, "image/webp")


def test_replace_with_other_extension_deletes_old_object(
    client: TestClient,
    owner: dict[str, str],
    storage: FakeStorage,
    listing: tuple[str, str],
    test_db: psycopg.Connection[Any],
) -> None:
    session_id, item_id = listing
    assert put_photo(client, owner, session_id, item_id, JPEG).status_code == 200
    res = put_photo(client, owner, session_id, item_id, PNG, "photo.png", "image/png")
    assert res.status_code == 200, res.json()

    assert storage.deleted == [f"{session_id}/{item_id}.jpg"]
    assert list(storage.objects) == [f"{session_id}/{item_id}.png"]
    assert photo_url(test_db, session_id, item_id) == f"{BASE_URL}/{session_id}/{item_id}.png"


def test_replace_with_same_extension_overwrites(
    client: TestClient, owner: dict[str, str], storage: FakeStorage, listing: tuple[str, str]
) -> None:
    session_id, item_id = listing
    assert put_photo(client, owner, session_id, item_id, JPEG).status_code == 200
    newer = JPEG + b"-newer"
    assert put_photo(client, owner, session_id, item_id, newer).status_code == 200

    assert storage.deleted == []
    assert storage.objects == {f"{session_id}/{item_id}.jpg": (newer, "image/jpeg")}


def test_replacing_imported_jpeg_deletes_it(
    client: TestClient,
    owner: dict[str, str],
    storage: FakeStorage,
    listing: tuple[str, str],
    test_db: psycopg.Connection[Any],
) -> None:
    """匯入資料的副檔名有 .jpeg；上傳 jpg 後路徑變成 .jpg，舊的 .jpeg 要刪除。"""
    session_id, item_id = listing
    set_photo_url(test_db, session_id, item_id, f"{BASE_URL}/{session_id}/{item_id}.jpeg")
    assert put_photo(client, owner, session_id, item_id, JPEG).status_code == 200
    assert storage.deleted == [f"{session_id}/{item_id}.jpeg"]


@pytest.mark.parametrize(
    "old_url_path",
    [
        "https://elsewhere.test/{s}/{i}.jpeg",  # 不是此 bucket 的網址
        "{base}/{s}/ITEM0000001.jpeg",  # 別的刊登的物件
        "{base}/{s}/{i}.jpeg/../ITEM0000001.jpeg",
    ],
)
def test_only_deletes_this_listings_own_object(
    client: TestClient,
    owner: dict[str, str],
    storage: FakeStorage,
    listing: tuple[str, str],
    test_db: psycopg.Connection[Any],
    old_url_path: str,
) -> None:
    session_id, item_id = listing
    old_url = old_url_path.format(base=BASE_URL, s=session_id, i=item_id)
    set_photo_url(test_db, session_id, item_id, old_url)
    assert put_photo(client, owner, session_id, item_id, JPEG).status_code == 200
    assert storage.deleted == []


def test_old_object_delete_failure_does_not_fail_upload(
    client: TestClient,
    owner: dict[str, str],
    storage: FakeStorage,
    listing: tuple[str, str],
    test_db: psycopg.Connection[Any],
) -> None:
    session_id, item_id = listing
    assert put_photo(client, owner, session_id, item_id, JPEG).status_code == 200
    storage.fail_delete = True
    res = put_photo(client, owner, session_id, item_id, PNG)
    assert res.status_code == 200, res.json()
    assert photo_url(test_db, session_id, item_id) == f"{BASE_URL}/{session_id}/{item_id}.png"


# ---------- 檔案檢查 ----------


def test_rejects_other_types_oversize_and_missing_field(
    client: TestClient,
    owner: dict[str, str],
    storage: FakeStorage,
    listing: tuple[str, str],
    test_db: psycopg.Connection[Any],
) -> None:
    session_id, item_id = listing
    gif = put_photo(client, owner, session_id, item_id, b"GIF89a....", "a.gif", "image/gif")
    assert_error(gif, 422, "VALIDATION_FAILED")
    assert gif.json()["errors"] == {"photo": ["只接受 jpg、png、webp 圖片"]}

    huge = JPEG + b"\x00" * (5 * 1024 * 1024)
    big = put_photo(client, owner, session_id, item_id, huge)
    assert_error(big, 422, "VALIDATION_FAILED")
    assert big.json()["errors"] == {"photo": ["檔案大小不可超過 5 MB"]}

    path = f"/api/authority/sessions/{session_id}/items/{item_id}/photo"
    missing = client.put(path, headers=owner, files={"image": ("a.jpg", JPEG, "image/jpeg")})
    assert_error(missing, 422, "VALIDATION_FAILED")
    assert missing.json()["errors"] == {"photo": ["必填"]}

    assert storage.objects == {}
    assert photo_url(test_db, session_id, item_id) is None


# ---------- 權限與場次鎖定 ----------


def test_started_session_is_locked(
    client: TestClient,
    owner: dict[str, str],
    storage: FakeStorage,
    test_db: psycopg.Connection[Any],
) -> None:
    before = photo_url(test_db, STARTED_SESSION, SEED_SELLING_ITEM)
    res = put_photo(client, owner, STARTED_SESSION, SEED_SELLING_ITEM, JPEG)
    assert_error(res, 409, "SESSION_LOCKED")
    assert storage.objects == {}
    assert photo_url(test_db, STARTED_SESSION, SEED_SELLING_ITEM) == before


def test_permissions(
    client: TestClient,
    owner: dict[str, str],
    neighbor: dict[str, str],
    storage: FakeStorage,
    listing: tuple[str, str],
) -> None:
    session_id, item_id = listing
    path = f"/api/authority/sessions/{session_id}/items/{item_id}/photo"
    files = {"photo": ("a.jpg", JPEG, "image/jpeg")}
    assert_error(client.put(path, files=files), 401, "UNAUTHORIZED")
    member = bearer(register(client)["token"])
    assert_error(client.put(path, headers=member, files=files), 403, "FORBIDDEN")
    # 同建築物的其他 Authority 也無權限
    assert_error(put_photo(client, neighbor, session_id, item_id, JPEG), 403, "FORBIDDEN")
    assert storage.objects == {}


def test_unknown_session_or_listing_is_404(
    client: TestClient,
    owner: dict[str, str],
    storage: FakeStorage,
    listing: tuple[str, str],
) -> None:
    session_id, _ = listing
    assert_error(put_photo(client, owner, "SESSION00000", "ITEM1201291", JPEG), 404, "NOT_FOUND")
    assert_error(put_photo(client, owner, session_id, "ITEM9999999", JPEG), 404, "NOT_FOUND")
    assert storage.objects == {}


# ---------- R2 失敗 ----------


def test_upload_failure_keeps_photo_url_and_hides_details(
    client: TestClient,
    owner: dict[str, str],
    storage: FakeStorage,
    listing: tuple[str, str],
    test_db: psycopg.Connection[Any],
) -> None:
    session_id, item_id = listing
    assert put_photo(client, owner, session_id, item_id, JPEG).status_code == 200
    storage.fail_upload = True
    res = put_photo(client, owner, session_id, item_id, PNG)

    assert_error(res, 502, "PHOTO_UPLOAD_FAILED")
    assert res.json() == {
        "success": False,
        "message": "照片上傳失敗，請稍後再試",
        "code": "PHOTO_UPLOAD_FAILED",
    }
    assert SECRET not in res.text
    assert storage.deleted == []
    assert photo_url(test_db, session_id, item_id) == f"{BASE_URL}/{session_id}/{item_id}.jpg"


def test_unconfigured_storage_is_503(
    client: TestClient,
    owner: dict[str, str],
    listing: tuple[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from backend.app.config import get_settings

    for name in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"):
        monkeypatch.setenv(name, "")
    get_settings.cache_clear()
    try:
        session_id, item_id = listing
        res = put_photo(client, owner, session_id, item_id, JPEG)
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
    assert_error(res, 503, "PHOTO_STORAGE_UNAVAILABLE")
