"""Error taxonomy for C03 services.

`code` is a stable machine-readable identifier used by tests and the API layer.
`http_status` maps the error onto the FastAPI layer.
"""


class C03Error(Exception):
    http_status = 400
    code = "c03_error"

    def __init__(self, message: str = "", *, code: str | None = None, http_status: int | None = None):
        super().__init__(message or self.code)
        if code is not None:
            self.code = code
        if http_status is not None:
            self.http_status = http_status
        self.message = message or self.code

    def to_dict(self) -> dict:
        return {"error": {"code": self.code, "message": self.message}}


class ValidationError(C03Error):
    http_status = 422
    code = "validation_error"


class NotFoundError(C03Error):
    http_status = 404
    code = "not_found"


class AccessDeniedError(C03Error):
    http_status = 403
    code = "forbidden"


class InvalidStateError(C03Error):
    http_status = 409
    code = "invalid_state"


class LimitExceededError(C03Error):
    http_status = 409
    code = "limit_exceeded"


class DuplicateError(C03Error):
    http_status = 409
    code = "duplicate"


class SignatureError(C03Error):
    http_status = 400
    code = "signature_invalid"


class CallbackRejected(C03Error):
    """A callback that was authenticated but refused; `reason` is recorded."""

    http_status = 400
    code = "callback_rejected"

    def __init__(self, reason: str):
        super().__init__(f"callback rejected: {reason}")
        self.reason = reason


class ProviderNotConfiguredError(C03Error):
    http_status = 503
    code = "provider_not_configured"

    def __init__(self, provider: str, missing_env: list[str]):
        super().__init__(
            f"provider '{provider}' is not configured; missing env: {', '.join(missing_env)}"
        )
        self.provider = provider
        self.missing_env = missing_env


class InjectedFault(RuntimeError):
    """Test-only fault raised by the deterministic fault-injection seam."""
