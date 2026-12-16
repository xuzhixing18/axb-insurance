from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.chat_threads.models import ChatThread

class ChatThreadRepository:

    def __init__(self, session: AsyncSession):
        self.session = session


    async def add(self, chat_thread: ChatThread):
        """新增会话"""
        self.session.add(chat_thread)


    async def list_by_user(self, user_id: int) -> list[ChatThread]:
        """根据用户ID获取会话列表"""
        chat_list = await self.session.scalars(
            select(ChatThread).where(ChatThread.user_id == user_id)
            .order_by(ChatThread.created_at.desc(),ChatThread.updated_at.desc())
        )
        return list(chat_list.all())

    async def check_owner(self, thread_id: UUID, user_id: int):
        """校验当前对话是否属于当前用户"""
        return await self.session.scalar(
            select(ChatThread).where(ChatThread.id == thread_id, ChatThread.user_id == user_id)
        )


    async def delete(self, chat_thread: ChatThread):
        """删除会话"""
        return await self.session.delete(chat_thread)


