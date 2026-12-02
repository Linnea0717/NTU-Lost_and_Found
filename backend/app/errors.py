"""API 錯誤：任何地方 raise ApiError，main.py 的 handler 會轉成失敗的回應信封。"""

FieldErrors = dict[str, list[str]]  # {欄位名稱: [訊息, ...]}，即 422 回應的 errors


class ApiError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        errors: FieldErrors | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.errors = errors


def validation_failed(errors: FieldErrors) -> ApiError:
    """欄位驗證失敗（422 VALIDATION_FAILED），errors 列出每個有問題的欄位。"""
    return ApiError(422, "VALIDATION_FAILED", "輸入資料有誤", errors)


def validation_error(field: str, message: str) -> ApiError:
    """只有單一欄位驗證失敗時的簡寫。"""
    return validation_failed({field: [message]})
