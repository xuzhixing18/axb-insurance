import asyncio

# 一、查询产品及条款
from app.infra.database import AsyncSessionFactory
from app.modules.product.service import ProductService

async def test_rag():
    async with AsyncSessionFactory() as session:
        service = ProductService(session)
        # 查询20条
        products = await service.query_by_category()

    # 取一个测试
    product = products[-1]
    print(product)

    # 二、文档解析
    from mineru import MinerU
    from app.core.config import settings

    # 创建客户端，Precision 模式，需要Token
    client = MinerU(settings.rag.mineru_token)
    # 解析文件
    result = client.extract(f"../data/raw/kb/{product.clause_name}")

    # 将解析后的文件保存到test.py的同级目录
    with open(f"./{product.clause_name}.md", "w", encoding="utf-8") as f:
        f.write(result.markdown)

    # 三、文档优化
    from langchain.chat_models import init_chat_model

    MARKDOWN_OPTIMIZATION_PROMPT = """
    下面这份Markdown文档是从保险条款PDF解析得来，由于PDF中的各个小节是以表格形式存在，所以解析时出现错乱。你分析内容，帮我转为格式正确的Markdown，特别是标题编号要正确。
    - 标题等级要从1级标题开始，逐层增加，目录和文档名不计入标题等级。
    - 输出结果中不要包含正文开始之前的部分。
    - 输出结果只包含Markdown正文，不要解释或代码围栏。
    - 不要修改保险条款。
    """.strip()

    llm = init_chat_model(
        model=settings.llm.ds_model,
        api_key=settings.llm.ds_api_key,
        extra_body={'thinking': {'type': 'disabled'}},
        max_tokens=10000
    )

    response = llm.invoke([
        {"role": "system", "content": MARKDOWN_OPTIMIZATION_PROMPT},
        {"role": "user", "content": result.markdown},
    ])
    markdown = response.content

    # 四、文档切分
    from uuid import uuid4
    from langchain_core.documents import Document
    from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
    from app.rag.models import ParentChunk

    # 1.准备TextSpliter
    # 1.1.markdown切分器，切父块
    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[
            ("#", "h1"),
            ("##", "h2"),
            ("###", "h3"),
            ("####", "h4"),
        ],
        # 去除分块的标题
        strip_headers=True,
    )
    # 1.2.递归切分器，切子块
    child_splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
        separators=["\n\n", "\n", "。", "；", ";", "，", ","],
        keep_separator="end",
    )

    # 2.先用markdown切分，得到父块小节信息
    sections = markdown_splitter.split_text(markdown)

    # 3.处理父子块
    parent_chunks: list[ParentChunk] = []
    child_chunks: list[Document] = []

    # 3.1.遍历父块小节
    for section in sections:
        # 3.1.生成章节路径，section.metadata就是每一级标题的字典，values刚好得到标题列表
        section_path = list(section.metadata.values())
        # 3.2.组织 parent_chunk
        parent = ParentChunk(
            id=uuid4(),
            product_id=product.id,
            content=section.page_content,
            section_path=section_path,
            clause_name=product.clause_name
        )
        parent_chunks.append(parent)

        # 3.3.利用递归切分，切分父块，得到子块;
        # 重新组织section的metadata，会作为所有子块的metadata
        section.metadata = {
            "product_id": product.id,
            "parent_id": str(parent.id)
        }
        # 3.4.切分section，生成child的Document列表，并且沿用section的metadata
        children = child_splitter.split_documents([section])
        # 3.5.把父的section_path拼接到子content中，使信息完整
        section_path_header = "\n".join(section_path) + "\n"
        for c in children:
            c.page_content = section_path_header + c.page_content

        child_chunks.extend(children)

    # 五、存入向量库
    # 必须在循环外初始化并只删除一次、写入一次：放在循环内会重复创建客户端，
    # 且每次迭代都 delete 掉该产品已有向量，导致前面小节刚写入的数据又被删掉
    from langchain_ollama import OllamaEmbeddings
    from langchain_milvus import Milvus, BM25BuiltInFunction

    # 1.初始化向量模型
    embeddings = OllamaEmbeddings(
        model="qwen3-embedding:0.6b",  # 性价比高的模型
        dimensions=1024,  # 可选：减少维度以节省存储
    )

    print(f"url: {settings.rag.milvus_url}")
    # 2、初始化 VectorStore，会自动创建Collection
    vector_store = Milvus(
        embedding_function=embeddings,
        collection_name="insurance_collection",
        builtin_function=BM25BuiltInFunction(analyzer_params={"type": "chinese"}),
        vector_field=["dense", "sparse"],
        connection_args={"uri": settings.rag.milvus_url},
        auto_id=True,
    )

    # 3.先清理该产品旧向量，再一次性写入全部子块
    vector_store.delete(expr=f"product_id == {product.id}")
    vector_store.add_documents(child_chunks)


if __name__ == '__main__':
    # test_rag 是 async 函数，直接调用只会得到协程对象而不会执行，必须交给事件循环
    asyncio.run(test_rag())