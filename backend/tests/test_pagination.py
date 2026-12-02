import pytest

from backend.app.errors import ApiError
from backend.app.pagination import page_meta, page_params


def test_defaults_to_first_page_of_20() -> None:
    params = page_params()
    assert (params.page, params.page_size) == (1, 20)
    assert (params.offset, params.limit) == (0, 20)


@pytest.mark.parametrize("page_size", [0, 101])
def test_page_size_out_of_range_is_rejected(page_size: int) -> None:
    with pytest.raises(ApiError) as exc:
        page_params(page_size=page_size)
    assert exc.value.status == 422
    assert exc.value.code == "VALIDATION_FAILED"
    assert exc.value.errors is not None and "page_size" in exc.value.errors


@pytest.mark.parametrize("page_size", [1, 100])
def test_page_size_bounds_are_inclusive(page_size: int) -> None:
    assert page_params(page_size=page_size).page_size == page_size


def test_page_below_one_is_rejected() -> None:
    with pytest.raises(ApiError) as exc:
        page_params(page=0)
    assert exc.value.status == 422
    assert exc.value.errors is not None and "page" in exc.value.errors


def test_all_invalid_fields_are_reported_together() -> None:
    with pytest.raises(ApiError) as exc:
        page_params(page=0, page_size=0)
    assert exc.value.errors is not None
    assert set(exc.value.errors) == {"page", "page_size"}


def test_page_starting_at_record_1000_exceeds_limit() -> None:
    # page 51 × 20 筆從第 1001 筆開始
    with pytest.raises(ApiError) as exc:
        page_params(page=51, page_size=20)
    assert (exc.value.status, exc.value.code) == (422, "PAGE_LIMIT_EXCEEDED")


def test_last_allowed_page_stops_at_record_1000() -> None:
    # page 34 × 30 筆是第 991～1020 筆，只能取到第 1000 筆
    params = page_params(page=34, page_size=30)
    assert (params.offset, params.limit) == (990, 10)


@pytest.mark.parametrize(
    ("counted", "total", "capped"),
    [(0, 0, False), (135, 135, False), (1000, 1000, False), (1001, 1000, True)],
)
def test_meta_total_is_capped_at_1000(counted: int, total: int, capped: bool) -> None:
    # counted 是 SELECT COUNT(*) FROM (... LIMIT 1001) 的結果
    meta = page_meta(page_params(page=2, page_size=10), counted)
    assert meta == {"page": 2, "page_size": 10, "total": total, "total_capped": capped}
