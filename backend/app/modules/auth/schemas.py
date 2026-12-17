"""认证模块的请求/响应模型。"""

from pydantic import Field, field_validator

from app.common.schemas import BaseSchema


class RegisterRequest(BaseSchema):
    """用户注册"""

    username: str = Field(min_length=3, max_length=50, description="登录用户名")
    email: str = Field(
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
        description="邮箱地址",
    )
    password: str = Field(min_length=6, max_length=64, description="登录密码（至少 6 位）")
    display_name: str | None = Field(default=None, max_length=100, description="展示名称")

    @field_validator("username")
    @classmethod
    def strip_username(cls, value: str) -> str:
        return value.strip()


class LoginRequest(BaseSchema):
    """用户登录"""

    username: str = Field(min_length=1, max_length=50, description="登录用户名")
    password: str = Field(min_length=1, max_length=64, description="登录密码")


class UserSummaryResponse(BaseSchema):
    """用户信息摘要（绝不包含 password_hash 等敏感字段）"""

    id: int
    username: str
    email: str
    display_name: str | None


class TokenResponse(BaseSchema):
    """登录/注册成功后返回的令牌与用户信息"""

    access_token: str
    token_type: str = "bearer"
    expires_in: int  # 令牌有效期（秒）
    user: UserSummaryResponse
