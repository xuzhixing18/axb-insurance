from decimal import Decimal

from pydantic import field_validator

from backend.app.common.schemas import BaseSchema


class ProductResponse(BaseSchema):
    """保险产品响应结果"""

    id: int
    name: str
    clause_name: str
    category: int
    insurer: str
    image_url: str | None
    description: str | None
    min_premium: Decimal | None
    max_premium: Decimal | None
    target_group: str | None
    highlights: list[str]
    status: int

    @field_validator("highlights", mode="before")
    @classmethod
    def normalize_highlights(cls, value: list[str] | None) -> list[str]:
        return value or []