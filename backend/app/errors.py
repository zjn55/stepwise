"""统一错误：所有异常出口都转成接口契约里的 error 结构。"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .ai.models import AIGenerationError


class ApiError(Exception):
    def __init__(
        self, code: str, status: int, message: str, details: dict | None = None
    ):
        self.code = code
        self.status = status
        self.message = message
        self.details = details or {}


def _body(code: str, message: str, details: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return JSONResponse(
            status_code=exc.status, content=_body(exc.code, exc.message, exc.details)
        )

    @app.exception_handler(AIGenerationError)
    async def _ai_error(_: Request, exc: AIGenerationError):
        return JSONResponse(
            status_code=422,
            content=_body(
                "AI_FORMAT_INVALID",
                "AI 返回内容未通过校验，可重试",
                {"retryable": True, "errors": exc.errors},
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        # 不回显 Pydantic 的 input，缺失字段时它可能包含整个密码请求。
        if request.url.path.startswith("/api/auth/"):
            field = exc.errors()[0]["loc"][-1]
            if request.url.path.endswith("/merge-guest"):
                reason = "GUEST_ID_INVALID"
            elif field == "password":
                reason = "PASSWORD_INVALID"
            else:
                reason = "USERNAME_INVALID"
            return JSONResponse(
                status_code=422,
                content=_body(
                    "VALIDATION_FAILED", "请求体字段不合法", {"reason": reason}
                ),
            )
        return JSONResponse(
            status_code=422,
            content=_body(
                "VALIDATION_FAILED", "请求体字段不合法", {"errors": exc.errors()}
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        code = {401: "USER_ID_REQUIRED", 404: "NOT_FOUND"}.get(
            exc.status_code, "INTERNAL_ERROR"
        )
        return JSONResponse(
            status_code=exc.status_code, content=_body(code, str(exc.detail))
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):  # noqa: ARG001
        return JSONResponse(
            status_code=500, content=_body("INTERNAL_ERROR", "服务内部错误")
        )


def not_found(what: str) -> ApiError:
    return ApiError("NOT_FOUND", 404, f"{what}不存在或不属于当前用户")


def conflict(reason: str, message: str) -> ApiError:
    return ApiError("COURSE_STATE_INVALID", 409, message, {"reason": reason})
