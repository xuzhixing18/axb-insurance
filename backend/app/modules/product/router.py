from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal
from app.infra.database import get_session, AsyncSessionFactory
from app.modules.product.schemas import ProductResponse
from app.modules.product.service import ProductService

router = APIRouter(prefix="/api/v1/products", tags=["保险产品相关接口"])

# 抽取公共函数，来生成service
def get_product_service(session: AsyncSession = Depends(get_session)):
    return ProductService(session)

@router.get("", response_model=list[ProductResponse])
async def list_product(
    category: int | None = None,
    service: ProductService = Depends(get_product_service)
):
    # 调用Service，返回产品列表
    return await service.query_by_category(category)


@router.get("/candidates", response_model=list[ProductResponse])
async def list_candidates(
    categories: list[int] = Query(min_length=1),
    premium_min: Decimal | None = None,
    category_limit: int = Query(5, ge=1),
    service: ProductService = Depends(get_product_service),
) -> list[ProductResponse]:
    return await service.list_candidates(
        categories=categories,
        premium_min=premium_min,
        category_limit=category_limit,
    )