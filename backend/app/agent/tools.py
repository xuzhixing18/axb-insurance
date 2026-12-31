from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from fastapi.encoders import jsonable_encoder
from langchain_core.tools import tool
from app.infra.database import AsyncSessionFactory
from app.modules.product.models import Product
from app.modules.product.service import ProductService

if TYPE_CHECKING:
    # 仅用于类型标注：既避免启动阶段导入 app.rag 包提前初始化 Milvus/Embedding，
    # 也避免用 "rag.*" 顶层前缀二次加载模型导致 parent_chunks 表重复注册
    from app.rag.models import ParentChunk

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


@tool
async def retrieve_insurance_clause(
    query: str, k: int, product_id: int
):
    """查询指定保险产品的条款内容。

    Args:
        query: 需要从保险条款中查询的问题
        k: 返回的文档的数量
        product_id: 保险产品id
    """

    # 1.导入Retriever（延迟导入，避免启动阶段就建立 Milvus 连接）
    from app.rag import retriever

    # 2.检索
    chunks: list[ParentChunk] = await retriever.retrieve(query, k, product_id)

    # 3.把查询到的ParentChunk变成字符串
    results = [
        f"条款章节: {chunk.section_path}\n 保险条款内容:{chunk.content}"
        for chunk in chunks
    ]
    return results
