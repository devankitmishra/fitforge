import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

log = logging.getLogger("app.errors")


class AppError(Exception):
    """Domain error with a stable machine-readable code. Raised from services, mapped to JSON here."""

    status_code = 400

    def __init__(self, message: str, code: str = "bad_request", status_code: int | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        if status_code:
            self.status_code = status_code


class NotFound(AppError):
    status_code = 404

    def __init__(self, what: str = "Resource"):
        super().__init__(f"{what} not found", "not_found")


class Unauthorized(AppError):
    status_code = 401

    def __init__(self, message: str = "Not authenticated"):
        super().__init__(message, "unauthorized")


class Conflict(AppError):
    status_code = 409

    def __init__(self, message: str):
        super().__init__(message, "conflict")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": exc.code, "message": exc.message}})

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        details = [
            {"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "validation_error", "message": "Invalid input", "details": details}},
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"error": {"code": "internal", "message": "Something went wrong"}})
