from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession
from app.infra.database import get_session
from app.modules.chat_threads.schemas import ChatThreadResponse, ChatThreadCreate
from app.modules.chat_threads.service import ChatThreadService

router = APIRouter(prefix="/api/v1/chat-threads", tags=["会话相关接口"])

def get_chat_service(session: AsyncSession = Depends(get_session)):
    return ChatThreadService(session)

@router.post("", response_model=ChatThreadResponse)
async def add(
    user_id: Annotated[int, Header(alias="x-user-id")],
    request: ChatThreadCreate,
    service: ChatThreadService = Depends(get_chat_service)
):
    return await service.add(user_id, request.title)

@router.get("", response_model=list[ChatThreadResponse])
async def list_by_user(
        user_id: Annotated[int, Header(alias="x-user-id")],
        service: ChatThreadService = Depends(get_chat_service)
) -> list[ChatThreadResponse]:
    return await service.list_by_user(user_id)


@router.patch("/{thread_id}", response_model=ChatThreadResponse)
async def rename(
        thread_id: UUID,
        user_id: Annotated[int, Header(alias="x-user-id")],
        request: ChatThreadCreate,
        service: ChatThreadService = Depends(get_chat_service)
) -> ChatThreadResponse:
    return await service.rename(user_id, thread_id, request.title)


@router.delete("/{thread_id}")
async def delete(
        thread_id: UUID,
        user_id: Annotated[int, Header(alias="x-user-id")],
        service: ChatThreadService = Depends(get_chat_service)
) -> None:
    await service.delete(user_id, thread_id)




