"""全局异常处理器：将框架异常与业务异常统一为同构的 JSON 响应。

统一响应结构（含 detail 字段，兼容前端 `error?.detail ?? error?.message` 的解析方式）:
    {
        "code":       "机器可读错误码（见 app.core.error_codes）",
        "message":    "面向用户的错误描述",
        "detail":     "可选，结构化补充信息（如字段级校验错误）",
        "request_id": "可选，请求链路 ID（第二阶段中间件落地后稳定可用）"
    }

日志分级约定:
    - 4xx（预期失败）: warning，不记录堆栈，避免日志噪音
    - 5xx（内部错误）: error，记录完整堆栈（exc_info）

注意: 兜底处理器（Exception）在 debug=True 时不会生效，Starlette 会直接
返回 Traceback 页面便于本地排查；生产环境必须设置 APP_DEBUG=false。
"""

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.error_codes import (
    HTTP_ERROR,
    INTERNAL_ERROR,
    METHOD_NOT_ALLOWED,
    NOT_FOUND,
    VALIDATION_ERROR,
)
from app.core.exceptions import AppError
from backend.app.core.config import settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)

# 框架层 HTTP 状态码 -> 错误码映射（按需扩展）
_STATUS_CODE_MAP = {
    404: NOT_FOUND,
    405: METHOD_NOT_ALLOWED,
}


class ErrorResponse(BaseModel):
    """统一的错误响应体。"""

    code: str
    message: str
    detail: object | None = None
    request_id: str | None = None


def _current_request_id() -> str | None:
    """读取请求上下文中的 request_id（由第二阶段的请求上下文中间件写入）。"""
    context = structlog.contextvars.get_contextvars()
    return context.get("request_id")


def _build_response(
    status_code: int,
    code: str,
    message: str,
    detail: object | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        code=code,
        message=message,
        detail=detail,
        request_id=_current_request_id(),
    )
    # exclude_none=True: detail/request_id 缺失时不输出，保持响应体精简
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(exclude_none=True),
    )


def _request_info(request: Request) -> dict[str, str]:
    """提取日志所需的请求元信息。"""
    return {"method": request.method, "path": request.url.path}


async def handle_app_error(request: Request, ex: AppError) -> JSONResponse:
    """业务异常：状态码与响应内容完全由异常自身决定。"""
    if ex.status_code >= 500:
        logger.error(
            "业务异常(服务器错误)",
            **_request_info(request),
            status_code=ex.status_code,
            code=ex.code,
            exc_info=ex,
        )
    else:
        logger.warning(
            "业务异常",
            **_request_info(request),
            status_code=ex.status_code,
            code=ex.code,
            message=ex.message,
        )
    return _build_response(ex.status_code, ex.code, ex.message, ex.details)


async def handle_http_exception(request: Request, ex: StarletteHTTPException) -> JSONResponse:
    """框架层 HTTP 异常（404/405 等），保持原有状态码与响应头。"""
    code = _STATUS_CODE_MAP.get(ex.status_code, HTTP_ERROR)
    message = str(ex.detail) if ex.detail else "HTTP 请求处理失败"

    if ex.status_code >= 500:
        logger.error(
            "HTTP异常",
            **_request_info(request),
            status_code=ex.status_code,
            exc_info=ex,
        )
    else:
        logger.warning(
            "HTTP异常",
            **_request_info(request),
            status_code=ex.status_code,
            message=message,
        )

    response = _build_response(ex.status_code, code, message, detail=message)
    # 保留框架附加的响应头（如 401 的 WWW-Authenticate）
    if ex.headers:
        response.headers.update(ex.headers)
    return response


async def handle_validation_error(request: Request, ex: RequestValidationError) -> JSONResponse:
    """请求参数校验失败（422），detail 保留字段级错误信息。"""
    errors = [
        {
            "loc": list(err.get("loc", ())),
            "msg": err.get("msg", ""),
            "type": err.get("type", ""),
        }
        for err in ex.errors()
    ]
    logger.warning("请求参数校验失败", **_request_info(request), errors=errors)
    return _build_response(422, VALIDATION_ERROR, "请求参数校验失败", detail=errors)


async def handle_unexpected_error(request: Request, ex: Exception) -> JSONResponse:
    """兜底处理器：任何未捕获异常统一返回 500，不向客户端泄露内部细节。"""
    logger.error("未捕获异常", **_request_info(request), exc_info=ex)
    # 仅调试环境通过 detail 回传异常信息，生产环境只记录日志
    detail = str(ex) if settings.app.debug else None
    return _build_response(500, INTERNAL_ERROR, "服务器内部错误，请稍后重试", detail=detail)


def build_exception_handlers() -> dict:
    """构建全局异常处理器映射，通过 FastAPI 构造参数注入。

    必须在 FastAPI 实例化时注入（而非实例化后 add_exception_handler），
    以保证中间件栈构建时处理器已就位、且不被框架默认处理器覆盖。
    """
    return {
        AppError: handle_app_error,
        StarletteHTTPException: handle_http_exception,
        RequestValidationError: handle_validation_error,
        Exception: handle_unexpected_error,
    }
