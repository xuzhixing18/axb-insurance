from sqlalchemy import BigInteger, SMALLINT, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.common.models import Base, CreateAtMixin, UpdateAtMixin
from app.modules.user.enums import UserStatus


class User(Base, CreateAtMixin, UpdateAtMixin):
    """保险商城用户账户（映射 deploy/postgres/init/01-init-biz-schema.sql 中的 users 表）"""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="用户ID")
    username: Mapped[str] = mapped_column(String(80), unique=True, comment="登录用户名")
    email: Mapped[str] = mapped_column(String(160), unique=True, comment="用户邮箱")
    password_hash: Mapped[str] = mapped_column(String(255), comment="加密后的登录密码(BCrypt)")
    display_name: Mapped[str | None] = mapped_column(String(100), comment="用户展示名称")
    status: Mapped[int] = mapped_column(
        SMALLINT(),
        default=UserStatus.ACTIVE,
        server_default=str(UserStatus.ACTIVE.value),
        comment="账户状态,1:正常,2:禁用",
    )
