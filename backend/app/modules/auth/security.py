"""认证安全工具：bcrypt 密码哈希与 JWT 签发/解析。"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import bcrypt
import jwt

from app.core.config import settings
from app.core.error_codes import TOKEN_EXPIRED, TOKEN_INVALID
from app.core.exceptions import UnauthorizedError

# bcrypt 只处理密码前 72 字节，超出部分被静默截断，因此统一在此截断，
# 保证 hash 与校验使用同一段字节（避免用户输入超长密码时出现校验不一致）。
_BCRYPT_MAX_BYTES = 72


def hash_password(password: str) -> str:
    """生成 bcrypt 密码哈希（数据库只存哈希，绝不存明文）。"""
    password_bytes = password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """校验明文密码与哈希是否匹配。"""
    password_bytes = password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    try:
        return bcrypt.checkpw(password_bytes, password_hash.encode("utf-8"))
    except ValueError:
        # 哈希格式非法时按不匹配处理，避免异常穿透到上层
        return False


def create_access_token(user_id: int) -> str:
    """为指定用户签发 access token。"""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),  # JWT 规范中 sub 为字符串
        "iat": now,
        "exp": now + timedelta(minutes=settings.auth.access_token_expire_minutes),
        "jti": uuid4().hex,  # 令牌唯一标识，便于未来实现吊销/审计
    }
    return jwt.encode(payload, settings.auth.jwt_secret, algorithm=settings.auth.jwt_algorithm)


def decode_access_token(token: str) -> int:
    """解析并校验 access token，返回 user_id。

    过期与非法统一抛出 UnauthorizedError(401)，由全局异常处理器转换为标准响应。
    """
    try:
        payload = jwt.decode(
            token,
            settings.auth.jwt_secret,
            algorithms=[settings.auth.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError(code=TOKEN_EXPIRED, message="登录状态已过期，请重新登录") from None
    except jwt.InvalidTokenError:
        raise UnauthorizedError(code=TOKEN_INVALID, message="登录凭证无效，请重新登录") from None
    try:
        return int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise UnauthorizedError(code=TOKEN_INVALID, message="登录凭证无效，请重新登录") from None
