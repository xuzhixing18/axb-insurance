from uuid import uuid4, UUID
from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from backend.app.common.models import Base, CreateAtMixin, UpdateAtMixin

class ChatThread(Base, CreateAtMixin, UpdateAtMixin):
    """用户与智能客服的会话元数据"""

    __tablename__ = "chat_threads"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True,
        default=uuid4, comment="会话ID")
    user_id: Mapped[int] = mapped_column(BigInteger, comment="用户ID")
    title: Mapped[str] = mapped_column(String(200), comment="会话标题")