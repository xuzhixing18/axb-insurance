import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.citations import last_turn_sources
from app.core.exceptions import ChatThreadsNotFoundError
from app.core.logging import get_logger
from app.modules.chat.schemas import ChatRequest
from app.modules.chat_threads.repository import ChatThreadRepository

logger = get_logger(__name__)

# SSE 心跳间隔（秒）：LLM 长时间无 token 输出时发送注释帧保活，
# 防止反向代理（如 nginx proxy_read_timeout）或浏览器在等待期间断开连接。
HEARTBEAT_INTERVAL_SECONDS = 15.0

# SSE 心跳帧（注释帧，客户端忽略）。
_KEEP_ALIVE_FRAME = ": keep-alive\n\n"


def _sse_event(event: str, payload: Any) -> str:
    """编码一帧 SSE 事件；payload 经 JSON 序列化（换行被转义，帧内安全）。"""
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _last_ai_reply(messages: list[BaseMessage]) -> str:
    """取最后一条最终 AI 回复文本（非流式节点的兜底）。"""
    for message in reversed(messages):
        if isinstance(message, AIMessage) and not message.tool_calls and message.text:
            return message.text
    return ""


class ChatService:
    """对话服务：校验会话归属后，将 Agent 回复以 SSE 帧逐 token 流式输出。"""

    def __init__(self, agent: CompiledStateGraph, session: AsyncSession):
        self.repo = ChatThreadRepository(session)
        self.agent = agent

    async def ensure_thread_owner(self, thread_id: UUID, user_id: int) -> None:
        """流式前的会话归属校验，必须在响应开始前调用。

        不能在流式生成器内部抛业务异常：Starlette 会先发送响应头再迭代生成器，
        此时已无法返回 404 等错误状态码。校验通过后顺手 commit，结束隐式事务，
        流式长连接期间不再占用数据库连接。
        """
        chat_thread = await self.repo.check_owner(thread_id, user_id)
        if not chat_thread:
            raise ChatThreadsNotFoundError(thread_id)
        await self.repo.session.commit()

    async def stream_chat(self, request: ChatRequest) -> AsyncIterator[str]:
        """流式回答用户消息，产出可迭代的 SSE 帧文本。

        前置条件：已通过 ensure_thread_owner 完成会话归属校验。
        帧协议（与前端 api.ts 的 SSE 解析器严格对齐）：
          event: message            data: "<token JSON字符串>"  —— 回复增量，前端逐段拼接
          event: additional_info    data: {"clause_sources": [...]} —— 条款引用来源，前端挂到本条回复
          event: error              data: {"message": "..."}         —— 流式期间出错，前端抛错
          : keep-alive                                            —— 心跳注释，前端忽略
        回复完成时服务端直接关闭连接，前端以读流读到 EOF 判定结束。
        """
        async for frame in self._iter_response_frames(request):
            yield frame

    async def _read_final_messages(self, config: dict[str, Any]) -> list[BaseMessage]:
        """读取本轮 checkpoint 最终状态中的消息列表。"""
        snapshot = await self.agent.aget_state(config)
        return (snapshot.values or {}).get("messages", [])

    async def _iter_response_frames(self, request: ChatRequest) -> AsyncIterator[str]:
        """把 Agent 事件流编码为 SSE 帧序列，附带心跳与错误帧。

        pump 任务将 token 帧写入队列；心跳任务按固定间隔写入保活帧；
        主循环只负责“取帧 -> 转发”，无超时逻辑，职责单一。
        队列元素约定：str=SSE 帧，None=流结束哨兵（不会与任何帧文本冲突）。
        """
        config = {"configurable": {"thread_id": str(request.thread_id)}}
        event_stream = self.agent.astream_events(
            {"messages": [HumanMessage(content=request.message)]},
            config,
            version="v2",
        )
        queue: asyncio.Queue[str | None] = asyncio.Queue()

        async def pump() -> None:
            streamed = False
            try:
                async for event in event_stream:
                    if event["event"] != "on_chat_model_stream":
                        continue
                    # 意图识别节点使用非流式调用，其模型事件不应展示给用户
                    if event.get("metadata", {}).get("langgraph_node") == "route":
                        continue
                    content = event["data"]["chunk"].content
                    if isinstance(content, str) and content:
                        streamed = True
                        await queue.put(_sse_event("message", content))
                # 静态节点（chitchat/占位工作流等）直接产出 AIMessage，不会产生
                # on_chat_model_stream 事件；未流式输出过 token 时从最终状态补发整段回复，
                # 否则前端收不到任何 message 帧
                messages = await self._read_final_messages(config)
                if not streamed:
                    reply = _last_ai_reply(messages)
                    if reply:
                        await queue.put(_sse_event("message", reply))
                    else:
                        await queue.put(_sse_event("error", {"message": "暂时无法提供服务，请稍后重试"}))

                # 条款引用溯源：本轮 retrieve_insurance_clause 工具产出的来源（ToolMessage.artifact）
                # 归属到本轮最终回复，以 additional_info 帧下发，前端渲染角标与引用来源
                sources = last_turn_sources(messages)
                if sources:
                    await queue.put(_sse_event("additional_info", {"clause_sources": sources}))
                await queue.put(None)
            except Exception:
                # 在异常上下文中记录完整堆栈，对外只暴露友好错误帧
                logger.exception("Agent流式生成失败")
                await queue.put(_sse_event("error", {"message": "生成回答失败，请稍后重试"}))
                await queue.put(None)

        async def heartbeat() -> None:
            while True:
                await asyncio.sleep(HEARTBEAT_INTERVAL_SECONDS)
                await queue.put(_KEEP_ALIVE_FRAME)

        pump_task = asyncio.create_task(pump())
        heartbeat_task = asyncio.create_task(heartbeat())
        try:
            while True:
                frame = await queue.get()
                if frame is None:
                    return
                yield frame
        finally:
            # 客户端断开（GeneratorExit）或异常时：停止 pump 与心跳，关闭底层事件流，
            # 避免后台任务与 checkpointer 连接泄漏
            for task in (pump_task, heartbeat_task):
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            await event_stream.aclose()
