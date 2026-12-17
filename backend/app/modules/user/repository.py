from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.user.models import User


class UserRepository:
    """用户数据访问层"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def query_by_username(self, username: str) -> User | None:
        """按登录用户名查询"""
        return await self.session.scalar(select(User).where(User.username == username))

    async def query_by_email(self, email: str) -> User | None:
        """按邮箱查询"""
        return await self.session.scalar(select(User).where(User.email == email))

    async def query_by_id(self, user_id: int) -> User | None:
        """按主键查询"""
        return await self.session.scalar(select(User).where(User.id == user_id))

    async def add(self, user: User) -> None:
        """新增用户"""
        self.session.add(user)
