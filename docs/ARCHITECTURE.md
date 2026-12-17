# SocialMind Agent — 系统架构设计 (ARCHITECTURE)

## 1. 架构总览

SocialMind 采用 **分层模块化 + 自研轻量级 Agent Harness** 架构，坚持“确定性任务走确定性 Workflow，开放式推理走 Agent Loop”的务实原则。

```text
+-------------------------------------------------------------------+
|                     Interfaces (CLI / FastAPI)                    |
+---------------------------------+---------------------------------+
                                  |
+---------------------------------v---------------------------------+
|                      Lightweight Agent Harness                    |
|  AgentRuntime | AgentLoop (ReAct/FC) | ContextBuilder | State     |
|  ToolRegistry | SkillRegistry        | PermissionMgr  | TraceMgr  |
+-------------------+---------------------------+-------------------+
                    |                           |
+-------------------v----------+   +------------v-------------------+
|    Domain Services & Tools   |   |        Model Adapters          |
| Ingestion | Analysis | Reply |   | Mock | OpenAI | Gemini | ...   |
| MemoryMgr | GroupSum | Stats |   | DeepSeek | Anthropic | Ollama  |
+-------------------+----------+   +--------------------------------+
                    |
+-------------------v-----------------------------------------------+
|              Local Storage & Privacy Boundary                     |
|  SQLite + FTS5 (Source of Truth) | Markdown Memory Views          |
|  Privacy Redactor | Prompt Injection Guard                        |
+-------------------------------------------------------------------+
```

## 2. 关键架构决策（ADR 摘要）

1. **SQLite + FTS5 作为第一阶段唯一存储与检索引擎**
   - **原因**：零外部服务依赖、单文件便携、支持中文/多语种检索（FTS5 + Unicode61 与 LIKE 兜底）、事务级联删除可靠。
   - **演进**：在 `retrieval/` 中抽象 `Retriever` 接口，后续可平滑扩展向量检索与混合检索（BM25 + Embedding）。
2. **SQLite 为权威数据源（Single Source of Truth），Markdown 为同步视图**
   - **原因**：避免 SQLite 与 Markdown 长期双向写导致冲突。所有结构化写入先落 SQLite，再单向渲染至 `data/memory/<contact>.md`；若用户手改 Markdown，通过显式 `memory sync` 或编辑命令校验后写回 SQLite。
3. **自研轻量级 Agent Harness，而非绑定重型框架**
   - **原因**：个人工具要求可控 Token 预算、可追踪每一步工具调用、可强制执行隐私/权限检查与不可信数据隔离。自研核心不到千行，零黑盒。
4. **复用成熟微信 4.x 导出工具，不重复开发数据库解密器**
   - **原因**：微信 4.x 迭代快、内存/SQLCipher 变体维护成本高且存在合规与反病毒误报风险。SocialMind 仅消费标准文件格式（JSONL/JSON/CSV/TXT/MD）并提供轻量数据源适配器（`adapters/data_sources/`）。
5. **复用自有私有仓库工程规范**
   - 从 `leo-devops-template` 复用：最小权限 GitHub Actions（`permissions: contents: read`）、固定 SHA Action、Ruff + Pytest + 离线 Evals 流水线、安全守卫理念。
   - 从 `leo-agent-skills` 复用：`SKILL.md` Frontmatter + Trigger/Inputs/Procedure/Constraints/Evaluation 标准化结构与禁止私密数据入库规范。

## 3. 目录结构说明

严格遵循规划的 `src/socialmind/` 模块化布局，另在 `docs/` 下补充 `WECHAT_EXPORT_RESEARCH.md` 专门沉淀 Phase 0 微信 4.x 导出方案调研结论。
