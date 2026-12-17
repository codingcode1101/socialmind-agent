# SocialMind Agent — 开发路线图 (ROADMAP)

## Phase 0：项目初始化与调研（已完成）
- [x] 调研 Windows 微信 4.x 开源导出方案（Moect / WeFlow / wechat-chat-export / Weport / wxexport）
- [x] 评估并复用 `leo-devops-template` 与 `leo-agent-skills` 工程规范
- [x] 建立目录结构、`pyproject.toml`、`.gitignore`、`.env.example`、`Makefile`、GitHub Actions CI/Security
- [x] 完成 `PRD.md`、`ARCHITECTURE.md`、`DATA_SCHEMA.md`、`SECURITY.md`、`WECHAT_EXPORT_RESEARCH.md`、`AGENTS.md`

## Phase 1：最小可运行产品 MVP（已完成）
- [x] 统一 `Message` 模型与 5 种格式导入（JSONL / JSON / CSV / TXT / Markdown）+ 去重 + 增量 + 统计 + 容错
- [x] 预留 WeChat / Telegram / Discord 数据源适配器接口
- [x] SQLite + FTS5 存储与检索（联系人、时间范围、关键词、最近 N 条、上下文、统计、级联删除）
- [x] 隐私脱敏与 Prompt Injection 防护模块
- [x] 多模型 Adapter（Mock / OpenAI / Gemini / DeepSeek / Anthropic / Ollama / OpenAI-compatible）
- [x] 轻量级 Agent Harness 基础（ToolRegistry / SkillRegistry / ContextBuilder / AgentLoop / AgentRuntime / TraceManager / PermissionManager）
- [x] 核心功能：聊天分析（事实/观察/推测/建议四分法 + 引用）、AI 回复助手（7 种风格 + 人工确认）、联系人长期记忆基础读写、群聊总结基础流程
- [x] Typer + Rich CLI 与 FastAPI 基础接口
- [x] 虚构示例数据集、单元测试、集成测试与离线基线评估

## Phase 2：Agent 能力增强（已完成）
- [x] 深化 ReAct / Function Calling 多步工具规划、超时/预算控制、HITL 写操作审批钩子与多轮 `WorkingMemorySession`
- [x] SkillRegistry 按用户意图自动匹配并注入 `SKILL.md`
- [x] 联系人长期记忆自动增量抽取（`MemoryExtractor`）、敏感信息零入库防护与 Markdown 人工编辑校验同步（`memory sync`）
- [x] 深化社交互动分析（回复延迟中位数/P90、消息长度分布、频率趋势、ASCII 趋势图与 Markdown 报告导出）
- [x] 扩充 Agent Evals 黄金数据集（`evals/cases.json`）与 9 维度回归评测框架（`socialmind.evaluation.runner`）

## Phase 3：实际微信 4.x 数据接入（核心适配已完成）
- [x] 深度适配 `mofan6/Moect`、`hicccc77/WeFlow`、`zhuzhangxue/wechat-chat-export` 导出格式自动识别与字段映射
- [x] 完善 `WeChatAdapter` 对图片（OCR/sidecar）、引用回复、撤回/系统消息、语音转写文本、链接与文件的解析
- [x] Windows UTF-8 BOM / CRLF 兼容、目录级增量同步（`import-dir`）与 500 条批量幂等去重测试
- [x] 隐私脱敏导出器（`socialmind export --redact`）与微信安全接入指引（`socialmind wechat-guide`）
- [ ] （待用户本机实测）使用真实 Windows 微信 4.x 导出样本做一次端到端本地验证（绝不提交至 Git）

## Phase 4：产品化（已完成）
- [x] 内嵌零外链 Local-First Web UI 工作台（联系人管理、聊天记录浏览与 FTS5 检索、社交互动仪表盘、聊天分析与 7 风格 AI 回复、长期记忆管理、群聊智能总结、交互式 Agent 对话）
- [x] `socialmind serve` 一键本地 Web 启动与 `/tools/mcp` MCP Schema 暴露接口
- [x] Docker + `docker-compose.yml` 本机安全部署（非 root 容器、`127.0.0.1:8000` 仅本机绑定、`./data:/app/data` 持久化、`/health` 健康检查）
- [x] GitHub Actions CI 完整化（Ruff + Pytest + 9 维 Evals + `docker compose config` + Docker 镜像构建验证）
