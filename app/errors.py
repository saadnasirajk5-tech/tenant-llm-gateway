import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.logging_utils import request_id_var

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base error for all expected, client-safe gateway failures."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
        error_code: str = "APP_ERROR",
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code


class UpstreamLLMUnavailableError(AppError):
    def __init__(self, message: str = "Upstream LLM provider is unavailable") -> None:
        super().__init__(
            message=message,
            status_code=503,
            error_code="UPSTREAM_LLM_UNAVAILABLE",
        )


class TenantQuotaExceededError(AppError):
    def __init__(self, message: str = "Tenant quota exceeded") -> None:
        super().__init__(
            message=message,
            status_code=429,
            error_code="TENANT_QUOTA_EXCEEDED",
        )


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(
            message=message,
            status_code=401,
            error_code="UNAUTHORIZED",
        )


class InvalidWebhookSignatureError(AppError):
    def __init__(self, message: str = "Invalid webhook signature") -> None:
        super().__init__(
            message=message,
            status_code=401,
            error_code="INVALID_WEBHOOK_SIGNATURE",
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach predictable JSON error envelopes to the FastAPI app."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error_code": exc.error_code,
                "message": exc.message,
                "request_id": request_id_var.get(),
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_server_error")
        return JSONResponse(
            status_code=500,
            content={
                "error_code": "INTERNAL_ERROR",
                "message": "Internal server error",
                "request_id": request_id_var.get(),
            },
        )
