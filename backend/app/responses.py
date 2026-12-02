"""成功的回應信封（api.md 第 0 節）。失敗的信封由 main.py 的例外處理產生。"""

from typing import Any


def ok(data: Any) -> dict[str, Any]:
    return {"success": True, "data": data}


def ok_page(data: list[Any], meta: dict[str, Any]) -> dict[str, Any]:
    return {"success": True, "data": data, "meta": meta}
