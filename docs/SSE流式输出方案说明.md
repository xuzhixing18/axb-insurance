# Agent 流式输出（SSE）方案说明

> 适用接口：`POST /api/v1/chat`（与AI对话）
> 核心代码：[backend/app/modules/chat/service.py](../backend/app/modules/chat/service.py)、[backend/app/modules/chat/router.py](../backend/app/modules/chat/router.py)、[frontend/src/api.ts](../frontend/src/api.ts)
> 状态：已实施并通过端到端回归验证（2026-12-17）

---

## 1. 背景与目标

保险顾问 Agent 基于 LangGraph（`create_agent` + DeepSeek 模型）构建。改造前 `POST /api/v1/chat` 使用 `agent.ainvoke` **一次性**生成完整回复后整体返回，前端只能长时间等待后一次性渲染。

目标：实现 **token 级流式输出**——Agent 每生成一段文本立即推送给前端，以打字机效果渲染，同时保证：

- **性能高**：逐 token 直出、零缓冲；流式期间不占用数据库连接；客户端断开无资源泄漏；
- **可维护**：帧协议与前端契约严格对齐、职责分层清晰、类型安全；
- **联调成功**：前端 `streamChat` 已按既定 SSE 契约开发，后端必须完全对齐。

---

## 2. 方案总览

采用 **SSE（Server-Sent Events，`text/event-stream`）+ 后端异步任务队列** 架构：

```
浏览器 fetch 读流
      ▲
      │ token 帧 / error 帧 / 心跳帧（HTTP 流式传输，nginx 不缓冲）
      │
FastAPI StreamingResponse ── 主循环（取帧 → yield，职责单一）
                              ▲
                              │ asyncio.Queue[str | None]（FIFO 汇流点）
                    ┌─────────┴─────────┐
                    │                   │
              pump 任务             heartbeat 任务
          消费 astream_events     每 15s 入队保活帧
          产出 token 帧
                    ▲
                    │ version="v2"
              LangGraph Agent
         （checkpointer 持久化会话状态）
```

三个并发角色通过一个队列解耦：

| 角色 | 职责 | 关键约束 |
|---|---|---|
| pump 任务 | 消费 `agent.astream_events`，把 token 编码为 SSE 帧入队；异常时记日志 + 发 error 帧 | **永不被打断**（见 4.2） |
| heartbeat 任务 | 按固定间隔入队注释帧保活 | 循环直至被取消 |
| 主循环 | `await queue.get()` → yield 给客户端；收到哨兵 `None` 结束 | 不包含任何超时/异常分支 |

---

## 3. SSE 帧协议（前后端契约）

协议与 [frontend/src/api.ts](../frontend/src/api.ts) 的 SSE 解析器**严格对齐**：

| 帧 | 格式 | 用途 |
|---|---|---|
| 回复增量 | `event: message` + `data: "<token JSON字符串>"` | 前端 JSON.parse 后直接拼接到打字机 |
| 条款引用来源 | `event: additional_info` + `data: {"clause_sources": [...]}` | 流结束后下发本条回复的条款来源，前端挂到消息并渲染角标/引用列表 |
| 流中错误 | `event: error` + `data: {"message": "..."}` | 前端解析后抛 `ApiError` 展示 |
| 心跳 | `: keep-alive`（SSE 注释帧） | 保活连接，前端自动忽略 |

设计约束：

1. **message 的 data 必须是 JSON 字符串字面量**（如 `data: "你好"` 而非 `data: 你好`）。前端 `parseSseMessage` 对 data 做 `JSON.parse`，解析结果只有是 string 才会被当作文本片段拼接——若后端发送 JSON 对象（如 `{"done": true}`）会被 `JSON.stringify` 后当作文本拼进消息，产生脏内容。
2. **不需要 done 事件**：回复完成后服务端直接关闭流，前端以读到 EOF 判定结束。
3. 帧内文本经 `json.dumps(ensure_ascii=False)` 序列化，换行符被转义为 `\n`，不会破坏 SSE 按双换行分帧的结构。

---

## 4. 后端实现详解

### 4.1 流式引擎选型：`astream_events(version="v2")`

LangGraph 的 `CompiledStateGraph` 提供三种流式方式：

| 方式 | 粒度 | 结论 |
|---|---|---|
| `ainvoke` | 完整结果 | ❌ 非流式 |
| `astream(stream_mode="messages")` | 消息块（token 级） | 可用，但工具调用、多节点图场景下事件模型较粗 |
| `astream_events(version="v2")` | 细粒度事件（`on_chat_model_stream` 等） | ✅ 选用：标准事件模型，token 增量从 `event["data"]["chunk"].content` 提取，后续接入工具（条款检索）时无需更换流式机制 |

```python
event_stream = self.agent.astream_events(
    {"messages": [HumanMessage(content=request.message)]},
    {"configurable": {"thread_id": str(request.thread_id)}},  # 与 checkpointer 对齐
    version="v2",
)
```

### 4.2 pump / heartbeat / 主循环三角色与队列

**为什么需要队列**：`StreamingResponse` 只接受一个有序异步流，但帧有两个生产者（token 帧与心跳帧）。`asyncio.Queue` 是多生产者 → 单消费者汇流的标准管道：FIFO 保证 token 顺序，无界队列的 `put` 永不阻塞。

**为什么主循环不能直接取消 pump**：曾尝试的替代方案是用 `asyncio.wait_for(anext(stream), timeout=15)` 实现心跳——超时会**取消 `anext` 所在 task**，等于向底层 `astream_events` 生成器注入 `CancelledError`，生成器被关闭，流永久中断。因此 pump 必须独立运行、永不取消，心跳交给独立任务，主循环只从队列取帧。队列元素类型收紧为 `str | None`（`None` 为流结束哨兵），消费循环不含任何 `isinstance` 分支。

### 4.3 前置校验：`ensure_thread_owner`（关键坑）

会话归属校验（404）**必须放在路由层、响应开始之前**，而不是流式生成器内部：

- Starlette 新版 `StreamingResponse` 会**先发送 200 响应头，再迭代 body 生成器**；
- 生成器内抛出的业务异常无法再改变已发出的状态码，会触发 `RuntimeError: Caught handled exception, but response already started`，客户端拿到 200 + 断流而非 404。

因此拆分为两个方法：`ensure_thread_owner(thread_id, user_id)`（路由层调用，可抛 404）+ `stream_chat(request)`（纯流式，前置条件已在 docstring 声明）。校验通过后顺手 `session.commit()`，结束 SELECT 隐式开启的事务。

### 4.4 资源与连接治理

| 场景 | 处理 |
|---|---|
| 流式期间数据库连接 | `ensure_thread_owner` 中 commit 结束隐式事务，长连接期间**不占用连接池连接**（session 由 FastAPI 依赖在响应完成后统一关闭） |
| 客户端中途断开 | 主生成器收到 `GeneratorExit` → `finally` 取消 pump/heartbeat 两个任务并 `await event_stream.aclose()`，无后台任务与 checkpointer 连接泄漏 |
| 流中 LLM 异常 | pump 内 `logger.exception` 记录完整堆栈，对外仅发友好 error 帧 + 结束哨兵，不向 Starlette 抛异常 |
| 反向代理缓冲 | 响应头 `Cache-Control: no-cache` + `X-Accel-Buffering: no`，保证 token 及时到达前端（生产 nginx 场景） |

---

## 5. 方案对比

| 方案 | 首 token 延迟 | 实现复杂度 | 心跳保活 | 主要问题 |
|---|---|---|---|---|
| 非流式 `ainvoke`（原实现） | 全程等待 | 最低 | — | 用户体验差；长回复无任何反馈 |
| WebSocket | 低 | 高 | 双向 | 本场景只需服务端单向推送，双向能力冗余；需升级协议与连接管理 |
| 分块 JSON / NDJSON | 低 | 低 | 可自行实现 | 非标准事件格式，前端解析器需自造；缺少事件类型语义 |
| SSE 直接迭代（无心跳） | 低 | 低 | ❌ | LLM 长时间无输出时 nginx（`proxy_read_timeout`）/浏览器可能断连 |
| SSE + `wait_for(anext)` 心跳 | 低 | 中 | ✅ | **取消陷阱**：超时取消会破坏底层生成器，流中断（见 4.2） |
| **SSE + 队列 + 双任务（采用）** | 低（实测约 1s） | 中 | ✅ | 需注意队列哨兵与任务清理，已在 finally 统一处理 |

选择 SSE 的依据：HTTP 复用现有基础设施（认证头、错误码体系、nginx 代理）；单向服务端推送正好匹配"提问 → 逐 token 回复"的交互；前端已有成熟的 fetch + ReadableStream 解析器。

---

## 6. 关键设计要点清单

1. **token 粒度直出**：`on_chat_model_stream` 事件中 `chunk.content` 为非空 `str` 才发帧，空块（如思考模式残留）跳过；`langgraph_node == "route"` 的模型事件（意图识别）一律过滤，不展示给用户。
2. **静态节点回复兜底**：编排图里 chitchat/占位工作流等节点直接返回 `AIMessage`，不会产生 `on_chat_model_stream` 事件；若本轮未流出任何 token，pump 在流结束后 `aget_state` 读最终状态，取最后一条无 `tool_calls` 的 `AIMessage.text` 补发一条 `message` 帧（仍为空则发 `error` 帧）。
3. **前置校验在响应前**：所有可失败逻辑（归属校验）必须在路由 handler 返回 `StreamingResponse` 之前执行完毕。
4. **生成器内部不抛业务异常**：流中错误统一转 `event: error` 帧；`finally` 是唯一的资源回收出口。
5. **JSON 转义保证分帧安全**：`json.dumps(ensure_ascii=False)` 转义换行，帧永远单行 data。
6. **协议与前端契约双向注释**：`service.py` docstring 与 `api.ts` 解析器互相注明对方约定，改动必须同步。
7. **哨兵类型安全**：队列 `str | None`，`None` 不会与任何帧文本冲突；消费循环零分支。
8. **心跳间隔为模块常量**：`HEARTBEAT_INTERVAL_SECONDS = 15.0`，调整不侵入业务逻辑。
9. **前端配合**：`streamChat` 解析到 `error` 事件抛 `ApiError`；出错或中断时 `reader.cancel()` 释放后端流连接。
10. **条款引用溯源（additional_info）**：`retrieve_insurance_clause` 以 `response_format="content_and_artifact"` 返回两部分——给模型阅读的带 `[Sxxxxxx]` 编号的条款文本，以及结构化来源存入 `ToolMessage.artifact["sources"]`（不进模型上下文、随 checkpoint 持久化）。pump 在流结束后读取最终状态，经 `citations.last_turn_sources` 把本轮检索到的来源归属到最终回复，以 `additional_info` 帧下发 `{"clause_sources": [...]}`；payload 必须是对象而非裸数组（前端会把裸数组误判为 products）。历史接口复用同一投影逻辑 `map_assistant_sources`，保证刷新页面后引用不丢失。

---

## 7. 验证与回归

通过 httpx `ASGITransport` 进程内直调（真实 DeepSeek 流式）验证：

| 场景 | 结果 |
|---|---|
| 无 token 调用 | 401 PASS |
| 他人会话 | 404 PASS（校验前置生效） |
| 正常流式 | 200 + `text/event-stream`；token 帧 20~30 个；首帧延迟约 1s；全文拼接完整 |
| 客户端中途断开 | 服务正常清理，后续请求不受影响 |

前端 `npm run build`（tsc + vite）通过；SSE 帧格式与前端解析器逐帧对齐。

---

## 8. 未来扩展与已知限制

- **interrupt（方案确认）事件**：前端契约已预留解析（`api.ts` 的 `onInterrupt`），待方案保存工具链接入后，只需在 pump 中识别对应 LangGraph 事件并编码新帧类型，架构无需调整（`additional_info` 事件已随条款引用溯源实现，见第 6 节要点 10）。
- **decision 输入**（审批流重放）：前端 `streamChat` 已支持传 `decision`，后端 `ChatRequest` 暂未接收，随 interrupt 能力一并实现。
- **心跳帧计时语义**：当前为固定间隔（每 15s 一发），非"距上次输出 15s"语义；token 流活跃时偶发注释帧，开销可忽略。
- **会话历史接口**：`GET /chat-threads/{thread_id}/history` 已实现，并通过 `citations.map_assistant_sources` 重建每条助手回复的 `additional_info`（见 `项目说明文档.md` 7.1）。

---

## 9. 相关文件索引

| 文件 | 内容 |
|---|---|
| `backend/app/modules/chat/service.py` | 流式核心：`ensure_thread_owner` + `stream_chat` + `_iter_response_frames`（pump/heartbeat/队列） |
| `backend/app/modules/chat/router.py` | SSE 端点：前置校验 + `StreamingResponse` 头配置 |
| `backend/app/modules/chat/schemas.py` | `ChatRequest`（thread_id + message） |
| `backend/app/agent/insurance_advisor.py` | Agent 初始化（`create_agent` + checkpointer + 引用标注约束） |
| `backend/app/agent/tools.py` | `retrieve_insurance_clause` 工具：`content_and_artifact` 返回带 `[Sxxxxxx]` 编号的条款文本 + 结构化来源 |
| `backend/app/agent/citations.py` | 引用溯源投影：`map_assistant_sources`（按消息下标绑定来源）/ `last_turn_sources`（SSE 末轮来源） |
| `frontend/src/api.ts` | `streamChat` SSE 解析器（message/interrupt/additional_info/error） |
| `frontend/src/AdvisorPage.tsx` | 打字机渲染（`appendAssistantChunk`） |
| `docs/项目说明文档.md` | 接口清单（7.1/7.2）与前端契约说明 |
