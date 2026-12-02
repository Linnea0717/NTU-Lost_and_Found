"""帳號欄位的正規化與驗證（api.md 第 2 節）。"""

import pytest

from backend.app.fields import normalize_phone


@pytest.mark.parametrize(
    ("raw", "stored"),
    [
        ("0912345678", "0912345678"),
        ("0912-345-678", "0912345678"),
        (" 02 3366 5959 ", "0233665959"),
        ("02-3366\t5959", "0233665959"),
    ],
)
def test_phone_drops_dashes_and_whitespace(raw: str, stored: str) -> None:
    assert normalize_phone(raw) == stored


@pytest.mark.parametrize("raw", ["", " - ", "+886912345678", "0912-abc-678", "0" * 21])
def test_phone_rejects_non_digits_empty_or_too_long(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize_phone(raw)
