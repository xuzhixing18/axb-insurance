"""处理统一业务异常

所有业务异常必须继承 AppError 或其语义化子类，由全局异常处理器
（app.core.error_handlers）统一转换为同构的 JSON 响应。

使用示例:
    raise ChatThreadsNotFoundError(thread_id)              # 404
    raise BadRequestError(message="预算必须大于 0")         # 400
    raise ConflictError(message="该产品已存在")             # 409
"""

from typing import Any

from app.core.error_codes import CHAT_THREAD_NOT_FOUND


class AppError(Exception):
    """业务异常基类。

    子类通过重写 __init__ 的默认参数固定语义（状态码/错误码/默认消息），
    抛错时以实例化方式携带动态上下文，例如:
        raise ChatThreadsNotFoundError(thread_id)
    """

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code                # 机器可读错误码（见 app.core.error_codes）
        self.message = message          # 面向用户的错误描述
        self.status_code = status_code  # HTTP 状态码
        self.details = details          # 可选：结构化补充信息（如字段级错误）


class BadRequestError(AppError):
    """请求语义错误 -> 400"""

    def __init__(self, code: str = "BAD_REQUEST", message: str = "请求参数错误",
                 details: Any | None = None) -> None:
        super().__init__(code=code, message=message, status_code=400, details=details)


class UnauthorizedError(AppError):
    """未认证 -> 401"""

    def __init__(self, code: str = "UNAUTHORIZED", message: str = "未登录或登录已过期",
                 details: Any | None = None) -> None:
        super().__init__(code=code, message=message, status_code=401, details=details)


class ForbiddenError(AppError):
    """无权限 -> 403"""

    def __init__(self, code: str = "FORBIDDEN", message: str = "无权访问该资源",
                 details: Any | None = None) -> None:
        super().__init__(code=code, message=message, status_code=403, details=details)


class NotFoundError(AppError):
    """资源不存在 -> 404"""

    def __init__(self, code: str = "NOT_FOUND", message: str = "资源不存在",
                 details: Any | None = None) -> None:
        super().__init__(code=code, message=message, status_code=404, details=details)


class ConflictError(AppError):
    """资源冲突 -> 409"""

    def __init__(self, code: str = "CONFLICT", message: str = "资源状态冲突",
                 details: Any | None = None) -> None:
        super().__init__(code=code, message=message, status_code=409, details=details)


class ChatThreadsNotFoundError(NotFoundError):
    """会话不存在或不属于当前用户"""

    def __init__(self, thread_id: Any | None = None) -> None:
        message = "会话不存在或会话不属于当前用户"
        if thread_id is not None:
            message = f"{message}, {thread_id}"
        super().__init__(code=CHAT_THREAD_NOT_FOUND, message=message)
