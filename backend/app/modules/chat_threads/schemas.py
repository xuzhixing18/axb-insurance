from datetime import datetime
from uuid import UUID

from pydantic import field_validator, Field
from backend.app.common.schemas import BaseSchema
from typing import Literal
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


class ChatHistoryResponse(BaseModel):
    """会话历史响应"""

    thread_id: UUID
    messages: list[ChatMessageResponse]
