from sqlalchemy import *
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.product.enums import ProductStatus
from app.modules.product.models import Product
from decimal import Decimal

class ProductRepository:

    def __init__(self, session: AsyncSession):
        self.session = session


    async def query_by_category(
            self, category: int | None = None) -> list[Product]:

        # 1.动态组装查询条件(产品状态必须是在售)
        conditions = [Product.status == ProductStatus.ON_SALE]
        if category:
            conditions.append(Product.category == category)

        # 2.执行查询
        result = await self.session.scalars(
            select(Product)
            .where(*conditions)
            .order_by(Product.id.asc())
        )

        # 3.返回结果
        return result.all()

    async def find_candidates(
        self,
        categories: list[int],
        premium_min: Decimal | None,
        category_limit: int,
    ) -> list[Product]:
        # 去重并保留调用方传入的险种顺序
        unique_categories = list(dict.fromkeys(categories))
        if not unique_categories:
            return []

        # 动态组装过滤条件(在售 + 指定险种 + 可选预算上限)
        conditions = [
            Product.status == ProductStatus.ON_SALE,
            Product.category.in_(unique_categories),
        ]
        if premium_min is not None:
            conditions.append(Product.min_premium < premium_min)

        # 窗口函数:按险种分组,组内按[最低保费升序(NULL最后),创建时间倒序,id倒序]编号
        row_number = func.row_number().over(
            partition_by=Product.category,
            order_by=(
                Product.min_premium.asc().nullslast(),
                Product.created_at.desc(),
                Product.id.desc(),
            ),
        ).label("rn")

        ranked = select(Product, row_number).where(*conditions).subquery()

        # 按险种入参顺序 + 组内编号排序,只取每组前 category_limit 条
        ranked_product = aliased(Product, ranked)
        category_order = case(
            {category: index for index, category in enumerate(unique_categories)},
            value=ranked.c.category,
            else_=len(unique_categories),
        )
        stmt = (
            select(ranked_product)
            .where(ranked.c.rn <= category_limit)
            .order_by(category_order.asc(), ranked.c.rn.asc())
        )

        result = await self.session.scalars(stmt)
        return list(result.all())