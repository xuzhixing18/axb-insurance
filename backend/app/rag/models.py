from uuid import UUID

from sqlalchemy import ARRAY, BigInteger, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.common.models import Base, CreateAtMixin

class ParentChunk(Base, CreateAtMixin):
    """父知识块"""

    __tablename__ = "parent_chunks"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, comment="父块的唯一标识"
    )
    product_id: Mapped[int] = mapped_column(BigInteger, comment="条款知识片段所属的产品id")
    clause_name: Mapped[str] = mapped_column(String(300), comment="条款名称")
    section_path: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, comment="知识片段的章节路径"
    )
    content: Mapped[str] = mapped_column(Text, comment="父块内容,完整的条款信息")