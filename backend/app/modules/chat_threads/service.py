from uuid import UUID

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.citations import map_assistant_sources
from app.core.exceptions import ChatThreadsNotFoundError
from app.modules.chat_threads.models import ChatThread
from app.modules.chat_threads.repository import ChatThreadRepository
from app.modules.chat_threads.schemas import ChatHistoryResponse, ChatMessageResponse

class ChatThreadService:

    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.session = session
        self.repo = ChatThreadRepository(session)
        self.agent = agent

    async def add(self, user_id: int, title: str) -> ChatThread:
        chat_thread = ChatThread(user_id=user_id, title=title)
        async with self.session.begin():
            await self.repo.add(chat_thread)
            await self.session.flush()
        await self.session.refresh(chat_thread)
        return chat_thread


    async def list_by_user(self, user_id: int) -> list[ChatThread]:
        return await self.repo.list_by_user(user_id)

    async def rename(self, user_id: int, thread_id: UUID, title: str) -> ChatThread:
        """重命名会话"""

        async with self.session.begin():
            chat_thread = await self.repo.check_owner(thread_id, user_id)
            if not chat_thread:
                raise ChatThreadsNotFoundError(thread_id)
            chat_thread.title = title

            await self.session.flush()
            await self.session.refresh(chat_thread)
        return chat_thread

    async def delete(self, user_id: int, thread_id: UUID) -> None:
        """删除会话"""
        async with (self.session.begin()):
            chat_thread = await self.repo.check_owner(thread_id, user_id)
            if not chat_thread:
                raise ChatThreadsNotFoundError(thread_id)

            await self.agent.checkpointer.adelete_thread(str(thread_id))
            await self.repo.delete(chat_thread)

    async def get_chat_history(self, thread_id: UUID, user_id: int) -> ChatHistoryResponse:
        """获取会话历史"""

        # 1.校验会话归属
        chat_thread = await self.repo.check_owner(thread_id, user_id)
        if not chat_thread:
            raise ChatThreadsNotFoundError(thread_id)

        # 2.构造LangGraph运行时配置(thread_id是checkpointer定位会话状态的唯一标识)
        config = {"configurable": {"thread_id": str(thread_id)}}
        # 3.异步读取Agent最新的状态快照
        snapshot = await self.agent.aget_state(config)
        # 4.将 LangChain 消息映射为前端契约的 {role, content, additional_info} 列表
        messages = (snapshot.values or {}).get("messages", [])
        # 按消息下标投影每条助手回复引用的条款来源（从 ToolMessage.artifact 重建）
        sources_by_index = map_assistant_sources(messages)
        msg_list = []
        for index, msg in enumerate(messages):
            if isinstance(msg, HumanMessage):
                role = "user"
            elif isinstance(msg, AIMessage):
                role = "assistant"
            else:
                continue

            # 用 .text 取纯文本：兼容 content 为块列表的情况，空内容消息直接跳过
            if msg.text:
                sources = sources_by_index.get(index)
                msg_list.append(
                    ChatMessageResponse(
                        role=role,
                        content=msg.text,
                        additional_info={"clause_sources": sources} if sources else None,
                    )
                )

        return ChatHistoryResponse(thread_id=thread_id, messages=msg_list)
