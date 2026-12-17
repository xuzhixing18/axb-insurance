"""认证相关 FastAPI 依赖：从请求头解析 JWT 并返回当前用户。"""

from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import TOKEN_INVALID
from app.core.exceptions import UnauthorizedError
from app.infra.database import get_session
from app.modules.auth.security import decode_access_token
from app.modules.user.enums import UserStatus
from app.modules.user.models import User
from app.modules.user.repository import UserRepository


def _extract_bearer_token(authorization: str | None) -> str:
    """从 Authorization 头提取 Bearer 令牌，缺失或格式错误抛 401。"""
    if not authorization:
        raise UnauthorizedError(code=TOKEN_INVALID, message="未提供登录凭证，请先登录")
    scheme, _, credentials = authorization.partition(" ")
    if scheme.lower() != "bearer" or not credentials.strip():
        raise UnauthorizedError(code=TOKEN_INVALID, message="登录凭证格式错误")
    return credentials.strip()


async def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    session: AsyncSession = Depends(get_session),
) -> User:
    """鉴权依赖：解析 Authorization: Bearer <token>，校验签名并返回当前用户。

    身份完全来源于令牌声明（sub=user_id），绝不信任客户端可伪造的裸请求头。
    所有需要登录的接口都应通过本依赖获取用户，例如:
        user: Annotated[User, Depends(get_current_user)]
    """
    token = _extract_bearer_token(authorization)
    user_id = decode_access_token(token)
    user = await UserRepository(session).query_by_id(user_id)
    # 结束查询自动开启的隐式事务（autobegin）：本依赖与业务 service 共用同一个
    # 请求级 session，若不结束，后续 service 的 session.begin() 会报
    # InvalidRequestError（A transaction is already begun on this Session）
    await session.commit()
    if user is None or user.status != UserStatus.ACTIVE:
        raise UnauthorizedError(code=TOKEN_INVALID, message="用户不存在或已被禁用")
    return user
