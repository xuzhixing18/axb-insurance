import sys
from contextlib import asynccontextmanager

from app.agent.insurance_advisor import init_insurance_advisor
from app.infra.checkpointer import (
    close_checkpointer,
    init_checkpointer,
)

from fastapi import FastAPI
import uvicorn
from app.core.error_handlers import build_exception_handlers
from backend.app.core.config import settings
from backend.app.core.logging import configure_logging, get_logger

configure_logging(settings.logging.level)
logger = get_logger(__name__)

# 初始化生命周期钩子函数
@asynccontextmanager
async def lifespan(app:FastAPI):
    logger.info(f"{settings.app.name}应用启动中,正在初始化...")
    from backend.app.infra.database import check_database, close_database
    try:
        await check_database()
        checkpointer = await init_checkpointer()
        # 初始化保险顾问Agent,将其保存到FastAPI的全局State中,任何进入FastAPI的请求都共享该State
        app.state.agent = init_insurance_advisor(checkpointer)
        yield
    finally:
        await close_checkpointer()
        await close_database()


app = FastAPI(
    title=settings.app.name,
    debug=settings.app.debug,
    lifespan=lifespan,
    exception_handlers=build_exception_handlers(),
)

@app.get("/", summary="服务根路径")
async def root() -> dict[str, str]:
    logger.info("服务根路径访问成功")
    return {
        "name": settings.app.name,
        "status": "running",
        "docs": "/docs",
    }

@app.get("/health", summary="健康监测接口")
async def health_check() -> dict[str,str]:
    logger.info("健康检查接口调用成功")
    return {"status": "ok"}

# 全局异常处理器已通过 exception_handlers 构造参数注入
# （见 app.core.error_handlers），覆盖业务异常、HTTP异常、参数校验与未知异常兜底
from app.modules.auth.router import router as auth_router
from app.modules.product.router import router as product_router
from app.modules.chat_threads.router import router as chat_threads_router
from app.modules.chat.router import router as chat_router

app.include_router(auth_router)
app.include_router(product_router)
app.include_router(chat_threads_router)
app.include_router(chat_router)

# Windows 下 Psycopg 的异步连接不能运行在 ProactorEventLoop 上，必须使用 SelectorEventLoop。
# 而当前版本的 Uvicorn 会在 Windows 下显式创建 ProactorEventLoop，从而绕过全局事件循环策略。
if __name__ == "__main__":
    uvicorn.run(
        "backend.app.main:app", host=settings.app.host,
        port=settings.app.port, reload=False,
        loop="asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto"
    )

