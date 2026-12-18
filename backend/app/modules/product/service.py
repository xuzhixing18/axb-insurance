from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.product.models import Product
from app.modules.product.repository import ProductRepository
from decimal import Decimal

class ProductService:

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ProductRepository(session)

    async def query_by_category(
        self, category: int | None = None,
    ) -> list[Product]:
        return await self.repo.query_by_category(category)

    async def list_candidates(
        self,
        categories: list[int],
        premium_min: Decimal | None,
        category_limit: int,
    ) -> list[Product]:
        return await self.repo.find_candidates(
            categories=categories,
            premium_min=premium_min,
            category_limit=category_limit,
        )
