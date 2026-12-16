from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import uvicorn
from app.core.exceptions import AppError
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
        yield
    finally:
        await close_database()


app = FastAPI(
    title=settings.app.name,
    debug=settings.app.debug,
    lifespan=lifespan,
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

# 全局异常处理器
@app.exception_handler(AppError)
def handle_exception(request: Request, ex: AppError):
    logger.error(f"处理异常, 请求路径: {request.url}, 异常信息: {ex}")
    return JSONResponse(
        status_code=ex.status_code,  # http状态码
        content={
            "code": ex.code,         # 错误码
            "message": ex.message    # 错误信息
        }
    )

from app.modules.product.router import router as product_router
from app.modules.chat_threads.router import router as chat_router
app.include_router(product_router)
app.include_router(chat_router)


if __name__ == "__main__":
    uvicorn.run("backend.app.main:app", host=settings.app.host, port=settings.app.port, reload=False)

