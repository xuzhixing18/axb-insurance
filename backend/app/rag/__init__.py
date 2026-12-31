from langchain_milvus import Milvus, BM25BuiltInFunction
from langchain_openai import OpenAIEmbeddings

from app.core.config import settings
from app.rag.pipeline import RAGPipeline
from app.rag.retriever import ParentChunkRetriever

# 1.初始化向量模型（通过 OpenAI 兼容协议调用远程 Embedding 服务，base_url 需为 .../v1）
# - check_embedding_ctx_length=False：非 OpenAI 官方端点需关闭，否则 langchain 会把文本
#   先按 OpenAI tiktoken 编码成 token id 数组发送；
# - 不传 dimensions：SiliconFlow 的 BAAI/bge-m3 不接受该参数（传了报 400 code=20015），
#   模型原生输出即为 1024 维，与 Milvus 集合 dense 字段维度一致。
embeddings = OpenAIEmbeddings(
    model=settings.rag.bge_model,  # 性价比高的模型
    base_url=settings.rag.bge_base_url,
    api_key=settings.rag.bge_api_key,
    check_embedding_ctx_length=False,
)

# 2、初始化 VectorStore，会自动创建Collection
vector_store = Milvus(
    embedding_function=embeddings,
    collection_name="insurance_collection",
    builtin_function=BM25BuiltInFunction(analyzer_params={"type": "chinese"}),
    vector_field=["dense", "sparse"],
    connection_args={"uri": settings.rag.milvus_url},
    auto_id=True,
)

# 3.创建Pipeline
rag_pipeline = RAGPipeline(vector_store)

# 4.创建Retriever
retriever = ParentChunkRetriever(vector_store)


# 5.关闭资源
def close_rag():
    rag_pipeline.close()
    vector_store.client.close()

# 指定要导出的资源,如果不指定,import * 时会导出所有资源
__all__ = ['embeddings', 'vector_store', 'rag_pipeline', 'retriever', 'close_rag']