from enum import IntEnum


class UserStatus(IntEnum):
    """用户账户状态编码（users.status 列，SMALLINT）。

    与 products 模块的 ProductStatus 模式一致：数据库存 SMALLINT 编码，
    代码层用 IntEnum 表达语义，避免字符串魔法值。
    """

    ACTIVE = 1    # 正常
    DISABLED = 2  # 禁用
