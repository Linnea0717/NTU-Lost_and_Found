"""回應信封（api.md 第 0 節）：以 create_app() 建立的 app 加上測試用路由，不連資料庫。"""

from typing import Any

import pytest
from fastapi import APIRouter, Depends, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from backend.app.errors import ApiError
from backend.app.main import create_app
from backend.app.pagination import PageParams, page_params
from backend.app.responses import ok


class ProbeBody(BaseModel):
    name: str
    price: int


class ProbeLimits(BaseModel):
    passwd: str = Field(min_length=8)
    price: int = Field(ge=0)


@pytest.fixture
def client() -> TestClient:
    probe = APIRouter(prefix="/api/probe")

    @probe.get("/ok")
    def probe_ok() -> dict[str, Any]:
        return ok({"value": 1})

    @probe.get("/conflict")
    def probe_conflict() -> None:
        raise ApiError(409, "ITEM_ALREADY_RESERVED", "此物品已被其他人預約")

    @probe.get("/paged")
    def probe_paged(params: PageParams = Depends(page_params)) -> dict[str, Any]:
        return ok(params.page_size)

    @probe.post("/body")
    def probe_body(body: ProbeBody) -> dict[str, Any]:
        return ok(body.name)

    @probe.post("/limits")
    def probe_limits(body: ProbeLimits) -> dict[str, Any]:
        return ok(None)

    @probe.get("/unauthorized")
    def probe_unauthorized() -> None:
        raise HTTPException(401, "請先登入", headers={"WWW-Authenticate": "Bearer"})

    @probe.get("/boom")
    def probe_boom() -> None:
        raise RuntimeError("database exploded")

    app = create_app(extra_routers=[probe])
    return TestClient(app, raise_server_exceptions=False)


def assert_failure(body: dict[str, Any], code: str) -> None:
    assert body["success"] is False
    assert body["code"] == code
    assert body["message"]
    assert "data" not in body


def test_unknown_api_path_returns_404_envelope(client: TestClient) -> None:
    res = client.get("/api/no-such-path")
    assert res.status_code == 404
    assert_failure(res.json(), "NOT_FOUND")


def test_success_is_wrapped_without_message_or_code(client: TestClient) -> None:
    res = client.get("/api/probe/ok")
    assert res.status_code == 200
    assert res.json() == {"success": True, "data": {"value": 1}}


def test_api_error_keeps_status_code_and_message(client: TestClient) -> None:
    res = client.get("/api/probe/conflict")
    assert res.status_code == 409
    assert res.json() == {
        "success": False,
        "message": "此物品已被其他人預約",
        "code": "ITEM_ALREADY_RESERVED",
    }


def test_non_integer_query_param_gives_field_error(client: TestClient) -> None:
    res = client.get("/api/probe/paged", params={"page_size": "abc"})
    assert res.status_code == 422
    body = res.json()
    assert_failure(body, "VALIDATION_FAILED")
    assert list(body["errors"]) == ["page_size"]
    assert body["errors"]["page_size"]


def test_out_of_range_page_size_gives_field_error(client: TestClient) -> None:
    res = client.get("/api/probe/paged", params={"page_size": 500})
    assert res.status_code == 422
    body = res.json()
    assert_failure(body, "VALIDATION_FAILED")
    assert list(body["errors"]) == ["page_size"]


def test_invalid_body_lists_each_failing_field(client: TestClient) -> None:
    res = client.post("/api/probe/body", json={"price": "free"})
    assert res.status_code == 422
    body = res.json()
    assert_failure(body, "VALIDATION_FAILED")
    assert set(body["errors"]) == {"name", "price"}


def test_unhandled_exception_returns_500_without_internal_details(client: TestClient) -> None:
    res = client.get("/api/probe/boom")
    assert res.status_code == 500
    body = res.json()
    assert_failure(body, "INTERNAL_ERROR")
    assert "exploded" not in res.text


def test_root_serves_frontend_index(client: TestClient) -> None:
    res = client.get("/")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/html")


def test_constraint_messages_are_in_chinese_with_the_limit(client: TestClient) -> None:
    res = client.post("/api/probe/limits", json={"passwd": "short", "price": -1})
    assert res.status_code == 422
    errors = res.json()["errors"]
    assert errors["passwd"] == ["至少 8 個字元"]
    assert errors["price"] == ["須大於或等於 0"]


def test_http_exception_keeps_its_message_and_headers(client: TestClient) -> None:
    res = client.get("/api/probe/unauthorized")
    assert res.status_code == 401
    assert res.headers["www-authenticate"] == "Bearer"
    assert res.json() == {"success": False, "message": "請先登入", "code": "UNAUTHORIZED"}
