from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from .models import ChatThread
from .repository import ChatThreadRepository
from ...core.exceptions import ChatThreadsNotFoundError


class ChatThreadService:

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ChatThreadRepository(session)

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
        async with self.session.begin():
            chat_thread = await self.repo.check_owner(thread_id, user_id)
            if not chat_thread:
                raise ChatThreadsNotFoundError(thread_id)
            await self.repo.delete(chat_thread)
