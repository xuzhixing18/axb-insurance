from langchain_milvus import Milvus
from app.infra.database import AsyncSessionFactory
from app.rag.repository import ParentChunkRepository

class ParentChunkRetriever:

    def __init__(self, vector_store: Milvus):
        self._vector_store = vector_store

    async def retrieve(self, query: str, k: int, product_id: int):
        # 1.语义召回和用户问题相关的子块 list[Document]
        # child_chunks按相似度得分从高到低排序
        child_chunks = await self._vector_store.asimilarity_search(
            query,
            k=k,  # 返回得分最高的K条
            fetch_k=10,  # 初筛时返回的文档的数量
            expr=f"product_id == {product_id}",
        )

        # 2.从子块中拿到parent_id，并且去重（过滤缺失parent_id的子块）
        parent_ids = list(
            dict.fromkeys(
                parent_id
                for child in child_chunks
                if (parent_id := child.metadata.get("parent_id"))
            )
        )
        if not parent_ids:
            return []

        # 3.查询父块
        async with AsyncSessionFactory() as session:
            repo = ParentChunkRepository(session)
            parents = await repo.query_by_ids(parent_ids)


        # 4.把parents按照检索回来的顺序排序
        # 4.1.key是parent_id，value是ParentChunk
        parent_id_dict = {
            str(parent.id): parent
            for parent in parents
        }

        # 4.2.遍历parent_ids，逐一找到的parentChunk按照语义相似度排序（跳过库中缺失的父块）
        parent_chunks = [
            parent
            for parent_id in parent_ids
            if (parent := parent_id_dict.get(parent_id)) is not None
        ]

        return parent_chunks


