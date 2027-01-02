from datetime import datetime
from uuid import UUID

from pydantic import field_validator, Field
from app.common.schemas import BaseSchema
from typing import Any, Literal
from pydantic import BaseModel

class ChatThreadCreate(BaseSchema):
    """会话创建"""
    title: str = Field(default="新会话", min_length=1, max_length=20, description="会话标题")

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class ChatThreadResponse(BaseSchema):
    """会话响应"""

    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ChatMessageResponse(BaseModel):
    """历史消息"""

    role: Literal["user", "assistant"]
    content: str
    # 附加信息（当前仅助手回复有条款引用来源：{"clause_sources": [...]}），前端 normalizeHistoryMessages 消费
    additional_info: dict[str, Any] | None = None


class ChatHistoryResponse(BaseModel):
    """会话历史响应"""

    thread_id: UUID
    messages: list[ChatMessageResponse]
