# SocialMind Agent

> **Local-First · Privacy-First · Modular Design · Agent Harness · Human-in-the-Loop**

SocialMind 是一个面向个人的轻量化社交智能助手（Personal Social AI Agent）。它基于本地聊天记录、SQLite + FTS5 检索引擎、分层长期记忆与上下文工程，帮助你分析沟通习惯、检索历史约定、整理群聊信息，并生成自然且符合个人风格的回复建议。

## 核心特性（Phase 0 & Phase 1）

- **多格式聊天记录导入**：原生支持 `JSONL`、`JSON`、`CSV`、`TXT`、`Markdown`，支持单聊/群聊、时间范围过滤、增量去重、错误行容错与导入统计；预留 WeChat / Telegram / Discord 适配器接口。
- **SQLite + FTS5 本地检索**：支持按联系人、时间范围、关键词全文检索、最近 N 条、指定消息前后上下文及客观互动统计，支持删除联系人时级联清理消息、索引与记忆。
- **有据可查的聊天分析**：严格区分**客观事实（带时间与消息引用）**、**数据观察**、**不确定推测**与**可执行建议**，禁止将他人心理或感情状态断言为事实。
- **反模板化 AI 回复助手**：结合最近上下文、历史相关话题与联系人信息，支持 7 种表达风格（自然、幽默、简洁、真诚、正式、轻松、高情商），输出推荐回复、备选回复、思路与潜在沟通风险；仅提供建议，绝不自动发送。
- **轻量级 Agent Harness**：自研 `ToolRegistry`、`SkillRegistry`、`ContextBuilder`、`ModelAdapter`、`AgentLoop`、`TraceManager` 与 `PermissionManager`，简单任务走确定性 Workflow，复杂交互走 Agent Loop。
- **隐私与 Prompt Injection 防护**：默认本地运行，支持敏感信息脱敏、云端外传总开关与聊天内容不可信数据隔离。

## 快速开始

```bash
# 1. 安装依赖（推荐使用 uv）
uv sync --extra dev

# 2. 复制环境变量模板（默认使用 mock 模型，无需 API Key 即可完整体验）
cp .env.example .env

# 3. 导入示例虚构聊天记录
uv run socialmind import examples/sample_chat.jsonl

# 4. 查看联系人与检索消息
uv run socialmind contacts
uv run socialmind search --contact Alice --query 周末

# 5. 聊天分析与回复建议
uv run socialmind analyze --contact Alice --days 30
uv run socialmind reply --contact Alice --message "周末有空一起喝咖啡吗？" --style 自然

# 6. 群聊总结、互动分析与交互式对话
uv run socialmind summarize --group 技术交流群
uv run socialmind interaction --contact Alice
uv run socialmind chat

# 7. 启动本地 Web UI 工作台（仅绑定 127.0.0.1:8000）
uv run socialmind serve
# 或使用 Docker Compose 一键启动：
docker compose up --build
```

## 文档导航

- [产品需求文档 (PRD)](docs/PRD.md)
- [系统架构设计 (ARCHITECTURE)](docs/ARCHITECTURE.md)
- [数据模型设计 (DATA_SCHEMA)](docs/DATA_SCHEMA.md)
- [安全与隐私规范 (SECURITY)](docs/SECURITY.md)
- [开发路线图 (ROADMAP)](docs/ROADMAP.md)
- [微信 4.x 导出工具调研报告 (WECHAT_EXPORT_RESEARCH)](docs/WECHAT_EXPORT_RESEARCH.md)
- [Agent 协作规范 (AGENTS.md)](AGENTS.md)
