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

## Phase 2：Agent 能力增强（下一阶段）
- [ ] 深化 ReAct 多步工具规划与复杂自然语言多轮对话记忆
- [ ] 完善联系人长期记忆自动增量抽取、冲突消解与 Markdown 双向校验同步
- [ ] 完善社交互动分析指标（主动开聊率、回复延迟分位数、话题趋势图导出）
- [ ] 扩充 Agent Evals 黄金测试集（引用准确率、幻觉率、Prompt Injection 红队测试）
- [ ] 丰富 8 个核心 `SKILL.md` 的细粒度评估用例

## Phase 3：实际微信 4.x 数据接入
- [ ] 在 Windows 本机验证 `mofan6/Moect` 与 `zhuzhangxue/wechat-chat-export` 导出 JSONL/JSON 的实际字段映射
- [ ] 完善 `WeChatAdapter` 对图片、引用回复、撤回/系统消息、语音转写文本的解析
- [ ] 增量导入去重与大体积聊天库性能压测

## Phase 4：产品化
- [ ] Web UI（React + TypeScript）与联系人/聊天/统计仪表盘
- [ ] 可选向量检索 / 混合检索（BM25 + Embedding）与 MCP Server 暴露
- [ ] Docker 部署与完整 CD 流水线
