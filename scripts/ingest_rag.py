"""RAG知识库构建脚本：查询所有保险产品，解析条款并写入向量库和数据库"""

import asyncio

from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory
from app.modules.product.service import ProductService
from app.rag import close_rag, rag_pipeline

logger = get_logger(__name__)


async def main() -> None:
    try:
        # 1.查询所有products
        async with AsyncSessionFactory() as session:
            service = ProductService(session)
            products = await service.query_by_category()
        logger.info(f"查询到 {len(products)} 个产品")

        # 2.逐个产品构建知识库
        for product in products:
            logger.info(f"正在构建知识库: {product.name}...")
            await rag_pipeline.ingest(product)
            logger.info(f"完成: {product.name}")

        logger.info("RAG知识库构建完成✅")
    finally:
        close_rag()


if __name__ == "__main__":
    asyncio.run(main())
