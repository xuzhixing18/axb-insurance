from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.agent.tools import query_candidate_products, retrieve_insurance_clause
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """
你是“安心保”的智能保险顾问。
你需要使用专业、准确、容易理解的语言回答用户的保险问题。
当信息不足时，应先向用户追问，一定不能编造任何保险产品或保障内容。
当用户询问保险条款问题时，必须调用工具查询条款，然后根据条款内容如实回答，不能自己编造任何内容。
引用条款回答时，必须在对应结论句末用方括号标注条款来源编号，例如“等待期为90天 [Sa1b2c3]”。
只能使用工具结果中实际出现的来源编号，严禁编造或改写编号；如果工具结果里没有相关条款，请如实告知未查到，不要标注来源。
"""

def init_insurance_advisor():
    """初始化保险顾问Agent"""

    # 1.初始化模型
    model = init_chat_model(
        model=settings.llm.ds_model,
        model_provider="deepseek",
        api_key=settings.llm.ds_api_key,
        base_url=settings.llm.ds_base_url,
        extra_body={"thinking": {"type": "disabled"}},
    )

    # 2.创建Agent（工具异常统一转为错误 ToolMessage，防止历史中残留未响应的 tool_calls）
    agent = create_agent(
        model=model,
        tools=[query_candidate_products, retrieve_insurance_clause],
        system_prompt=SYSTEM_PROMPT,
        # 让保险顾问Agent子图在同一个对话线程的多次调用之间，能够记住并累积自己的历史状态，而不是每次被调用时都“失忆”重来
        checkpointer=True
    )
    logger.info("保险顾问Agent初始化成功~✅️")
    return agent