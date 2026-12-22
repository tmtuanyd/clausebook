"""One error shape for every failure: {"error": {code, message, request_id}}."""

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from clausebook.domain.models import Model
from clausebook.services.errors import ErrorCode, ServiceError

log = structlog.get_logger()


class ErrorDetail(Model):
    code: ErrorCode
    message: str
    request_id: str


class ErrorBody(Model):
    error: ErrorDetail


def error_response(code: ErrorCode, message: str, status: int, request_id: str) -> JSONResponse:
    detail = ErrorDetail(code=code, message=message, request_id=request_id)
    return JSONResponse(ErrorBody(error=detail).model_dump(), status_code=status)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ServiceError)
    async def service_error(request: Request, error: ServiceError) -> JSONResponse:
        return error_response(error.code, error.message, error.status, request.state.request_id)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"][1:])
        message = f"{where}: {first['msg']}" if where else str(first["msg"])
        return error_response("invalid_request", message, 422, request.state.request_id)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        code: ErrorCode = "not_found" if error.status_code == 404 else "invalid_request"
        return error_response(code, str(error.detail), error.status_code, request.state.request_id)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception) -> JSONResponse:
        log.exception("request_crashed", exc_info=error)
        message = "Something went wrong on our side. Try again."
        return error_response("internal", message, 500, request.state.request_id)
