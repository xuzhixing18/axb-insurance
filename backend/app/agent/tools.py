from decimal import Decimal

from fastapi.encoders import jsonable_encoder
from langchain_core.tools import tool
from app.infra.database import AsyncSessionFactory
from app.modules.product.models import Product
from app.modules.product.service import ProductService


@tool
async def query_candidate_products(
        categories: list[int],
        premium_min: Decimal | None = None,
        category_limit: int = 3
):
    """
    根据险种和保费条件查询推荐给用户的候选保险产品。当用户咨询具体保险产品或需要保险产品推荐时使用。

    Args:
        categories: 产品分类列表，可选值为 medical、critical_illness、life、accident。
        premium_min: 最低保费上限，可选参数，只返回最低保费小于该值的产品。
        category_limit: 每个险种最多返回的产品数量，可选参数，默认为3
    """
    async with AsyncSessionFactory() as session:
        service = ProductService(session)
        # 按照用户需求,查询候选产品
        products: list[Product] = await service.list_candidates(categories, premium_min, category_limit)
        # 返回产品列表的JSON格式
        return jsonable_encoder(products)
