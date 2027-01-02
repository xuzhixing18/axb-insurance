"""RAG 引用溯源：从对话消息中提取条款来源信息。

约定：
- `retrieve_insurance_clause` 工具返回 (给模型阅读的文本, artifact)，
  结构化来源保存在 ToolMessage.artifact["sources"] 中（不进入模型上下文）；
- 一轮问答（最后一条 HumanMessage 之后）中出现的来源归属于该轮最终 AIMessage；
- SSE 推送与历史回放共用本模块的投影逻辑，保证页面刷新后引用不丢失。
"""

from collections.abc import Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage


def map_assistant_sources(messages: Sequence[BaseMessage]) -> dict[int, list[dict]]:
    """按消息下标映射每条最终助手回复所引用的条款来源列表。

    遍历规则：
    - HumanMessage：开始新一轮问答，清空待归属来源；
    - 带 ``sources`` artifact 的 ToolMessage：收集来源，按 source_id 去重保序；
    - 无 tool_calls 且有文本的 AIMessage：视为本轮最终回复，
      将待归属来源绑定到该消息下标后清空。
    """
    mapping: dict[int, list[dict]] = {}
    pending: list[dict] = []
    seen: set[str] = set()

    for index, message in enumerate(messages):
        if isinstance(message, HumanMessage):
            pending, seen = [], set()
        elif isinstance(message, ToolMessage):
            artifact = message.artifact
            sources = artifact.get("sources") if isinstance(artifact, dict) else None
            if isinstance(sources, list):
                for source in sources:
                    source_id = source.get("source_id") if isinstance(source, dict) else None
                    if source_id and source_id not in seen:
                        seen.add(source_id)
                        pending.append(source)
        elif isinstance(message, AIMessage) and not message.tool_calls and message.text:
            if pending:
                mapping[index] = list(pending)
            pending, seen = [], set()

    return mapping


def last_turn_sources(messages: Sequence[BaseMessage]) -> list[dict]:
    """提取最后一条Agent最终回复所引用的条款来源（用于 SSE 流结束后推送）。"""
    mapping = map_assistant_sources(messages)
    for index in range(len(messages) - 1, -1, -1):
        message = messages[index]
        if isinstance(message, AIMessage) and not message.tool_calls and message.text:
            return mapping.get(index, [])
    return []
