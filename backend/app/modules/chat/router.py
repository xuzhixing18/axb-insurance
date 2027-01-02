from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session

from app.modules.auth.deps import get_current_user
from app.modules.chat.schemas import ChatRequest
from app.modules.chat.service import ChatService
from app.modules.user.models import User

router = APIRouter(prefix="/api/v1/chat", tags=["与AI对话相关接口"])

def get_chat_service(request: Request, session: AsyncSession = Depends(get_session)) -> ChatService:
    """从应用全局状态获取 Agent 实例，构造对话服务。"""
    agent = request.app.state.agent
    return ChatService(agent, session)

@router.post("", summary="与AI对话（SSE流式输出）")
async def chat_stream(request: ChatRequest,
                      user: Annotated[User, Depends(get_current_user)],
                      chat_service: ChatService=Depends(get_chat_service)) -> StreamingResponse:
    """以 SSE（text/event-stream）逐 token 流式返回 Agent 回复。

    事件协议（与前端 api.ts 的 SSE 解析器对齐）：
      event: message          data: "<回复片段JSON字符串>"        —— 回复增量
      event: additional_info  data: {"clause_sources": [...]}   —— 条款引用来源
      event: error            data: {"message": "错误说明"}       —— 流式期间出错
      : keep-alive                                               —— 心跳注释，客户端应忽略
    回复完成后服务端关闭连接，客户端以读到 EOF 判定结束。
    """
    # 归属校验必须在响应开始前完成：Starlette 会先发送响应头再迭代生成器，
    # 生成器内抛出的 404 等业务异常无法再改变已发出的 200 状态码
    await chat_service.ensure_thread_owner(request.thread_id, user.id)
    return StreamingResponse(
        chat_service.stream_chat(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # 关闭反向代理缓冲，保证 token 及时送达前端
        },
    )
