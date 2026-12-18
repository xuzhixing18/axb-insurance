from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.infra.database import get_session
from app.modules.auth.deps import get_current_user
from app.modules.chat_threads.schemas import ChatThreadResponse, ChatThreadCreate, ChatHistoryResponse
from app.modules.chat_threads.service import ChatThreadService
from app.modules.user.models import User

router = APIRouter(prefix="/api/v1/chat-threads", tags=["会话相关接口"])

def get_chat_service(request: Request, session: AsyncSession = Depends(get_session)):
    return ChatThreadService(session, request.app.state.agent)

@router.post("", response_model=ChatThreadResponse)
async def add(
    user: Annotated[User, Depends(get_current_user)],
    request: ChatThreadCreate,
    service: ChatThreadService = Depends(get_chat_service)
):
    return await service.add(user.id, request.title)

@router.get("", response_model=list[ChatThreadResponse])
async def list_by_user(
        user: Annotated[User, Depends(get_current_user)],
        service: ChatThreadService = Depends(get_chat_service)
) -> list[ChatThreadResponse]:
    return await service.list_by_user(user.id)


@router.patch("/{thread_id}", response_model=ChatThreadResponse)
async def rename(
        thread_id: UUID,
        user: Annotated[User, Depends(get_current_user)],
        request: ChatThreadCreate,
        service: ChatThreadService = Depends(get_chat_service)
) -> ChatThreadResponse:
    return await service.rename(user.id, thread_id, request.title)


@router.delete("/{thread_id}")
async def delete(
        thread_id: UUID,
        user: Annotated[User, Depends(get_current_user)],
        service: ChatThreadService = Depends(get_chat_service)
) -> None:
    await service.delete(user.id, thread_id)


@router.get("/{thread_id}/history", response_model=ChatHistoryResponse)
async def get_chat_history(
        thread_id: UUID,
        user: Annotated[User, Depends(get_current_user)],
        service: ChatThreadService = Depends(get_chat_service)
) -> ChatHistoryResponse:
    return await service.get_chat_history(thread_id, user.id)



