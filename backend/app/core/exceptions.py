class AppError(Exception):
    """应用业务异常基类"""

    status_code: int = 500        # 默认http状态码
    code: str = "APP_ERROR"       # 默认错误码
    message: str = "服务器内部错误"  # 默认错误消息


class ChatThreadsNotFoundError(AppError):
    """会话不存在"""

    status_code: int = 400
    code: str = "CHAT_THREADS_NOT_FOUND"
    message: str = "会话不存在或会话不属于当前用户"
