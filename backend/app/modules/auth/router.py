from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.auth.deps import get_current_user
from app.modules.auth.schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserSummaryResponse,
)
from app.modules.auth.service import AuthService
from app.modules.user.models import User

router = APIRouter(prefix="/api/v1/auth", tags=["认证相关接口"])


def get_auth_service(session: AsyncSession = Depends(get_session)):
    return AuthService(session)


@router.post("/register", response_model=TokenResponse, status_code=201, summary="用户注册")
async def register(
    request: RegisterRequest,
    service: AuthService = Depends(get_auth_service),
):
    return await service.register(
        username=request.username,
        email=request.email,
        password=request.password,
        display_name=request.display_name,
    )


@router.post("/login", response_model=TokenResponse, summary="用户登录")
async def login(
    request: LoginRequest,
    service: AuthService = Depends(get_auth_service),
):
    return await service.login(request.username, request.password)


@router.get("/me", response_model=UserSummaryResponse, summary="获取当前登录用户信息")
async def me(user: Annotated[User, Depends(get_current_user)]):
    return user
