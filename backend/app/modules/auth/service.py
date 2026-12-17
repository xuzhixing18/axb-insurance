"""认证服务：注册与登录。"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.error_codes import EMAIL_TAKEN, INVALID_CREDENTIALS, USERNAME_TAKEN
from app.core.exceptions import ConflictError, UnauthorizedError
from app.modules.auth.schemas import TokenResponse, UserSummaryResponse
from app.modules.auth.security import create_access_token, hash_password, verify_password
from app.modules.user.enums import UserStatus
from app.modules.user.models import User
from app.modules.user.repository import UserRepository


def _build_token_response(user: User) -> TokenResponse:
    """组装令牌响应（签发 access token + 用户摘要）。"""
    return TokenResponse(
        access_token=create_access_token(user.id),
        token_type="bearer",
        expires_in=settings.auth.access_token_expire_minutes * 60,
        user=UserSummaryResponse.model_validate(user),
    )


class AuthService:

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = UserRepository(session)

    async def register(
        self,
        username: str,
        email: str,
        password: str,
        display_name: str | None,
    ) -> TokenResponse:
        """注册新用户（注册成功即视为已登录，直接返回令牌）。"""
        async with self.session.begin():
            if await self.repo.query_by_username(username):
                raise ConflictError(code=USERNAME_TAKEN, message="用户名已被占用")
            if await self.repo.query_by_email(email):
                raise ConflictError(code=EMAIL_TAKEN, message="邮箱已被注册")

            user = User(
                username=username,
                email=email,
                password_hash=hash_password(password),
                display_name=display_name,
                status=UserStatus.ACTIVE,
            )
            await self.repo.add(user)
            await self.session.flush()
        await self.session.refresh(user)
        return _build_token_response(user)

    async def login(self, username: str, password: str) -> TokenResponse:
        """登录：校验用户名密码，成功返回令牌。"""
        user = await self.repo.query_by_username(username)
        # 统一错误信息，不区分"用户不存在"与"密码错误"，防止用户名枚举攻击
        if user is None or not verify_password(password, user.password_hash):
            raise UnauthorizedError(code=INVALID_CREDENTIALS, message="用户名或密码错误")
        if user.status != UserStatus.ACTIVE:
            raise UnauthorizedError(code=INVALID_CREDENTIALS, message="账号已被禁用，请联系客服")
        return _build_token_response(user)
