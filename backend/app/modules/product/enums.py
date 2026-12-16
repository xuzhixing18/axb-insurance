from enum import IntEnum


class ProductCategory(IntEnum):
    MEDICAL = 1            # 医疗险
    CRITICAL_ILLNESS = 2   # 重疾险
    LIFE = 3               # 寿险
    ACCIDENT = 4           # 意外险

class ProductStatus(IntEnum):
    DRAFT = 0     # 新建
    PENDING = 1   # 待审核/报备中
    APPROVED = 2  # 已批准
    ON_SALE = 3   # 在售/生效
    OFF_SALE = 4  # 停售
    ARCHIVED = 5  # 归档