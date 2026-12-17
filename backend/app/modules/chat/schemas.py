from uuid import UUID
from pydantic import Field
from app.common.schemas import BaseSchema

class ChatRequest(BaseSchema):
    """用户聊天请求"""

    thread_id: UUID    # 既是业务会话ID,也是调用Agent时传给Checkpointer的会话标识
    message: str = Field(min_length=1, max_length=1000, description="用户消息")