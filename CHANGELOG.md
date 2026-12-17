# Changelog

All notable changes to SocialMind Agent will be documented in this file.

## [0.2.0] - 2026-12-17

### Added (Phase 2 — Agent Enhancement)
- Incremental contact memory extractor (`MemoryExtractor`) with provenance (`source_message_ids`), deduplication, and strict PII blocking so sensitive personal data is never persisted.
- Validated Markdown-to-SQLite memory reconciliation (`memory sync`) keeping SQLite as Single Source of Truth while supporting safe manual Markdown edits.
- Deep social interaction analytics (`InteractionAnalyzer`) computing message shares, session initiations, reply delay distributions (min/median/P90/max), length distributions, frequency trends, ASCII charts, and Markdown report export.
- Enhanced `AgentLoop` with intent-based `SkillRegistry` auto-routing, `WorkingMemorySession` multi-turn context, wall-clock timeout guard, and Human-in-the-loop write-tool approval hook.
- Upgraded interactive `socialmind chat` with `/contact`, `/extract`, and `/trace` commands, plus `socialmind memory extract|sync|delete`, `socialmind interaction`, `socialmind skills`, and matching FastAPI endpoints.
- Structured 9-dimension offline Agent Evals suite (`evals/cases.json` + `socialmind.evaluation.runner`).

## [0.1.0] - 2026-12-17

### Added (Phase 0 & Phase 1)
- Phase 0 technical research report on Windows WeChat 4.x export tools (`Moect`, `WeFlow`, `wechat-chat-export`, `Weport`, `wxexport`) and reusable engineering patterns from `leo-devops-template` and `leo-agent-skills`.
- Core project documentation: `PRD.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `DATA_SCHEMA.md`, `SECURITY.md`, `WECHAT_EXPORT_RESEARCH.md`, and `AGENTS.md`.
- Unified `Message` data model and multi-format ingestion pipeline (`TXT`, `Markdown`, `JSON`, `JSONL`, `CSV`) with deduplication, time-range filtering, incremental import, statistics, and error reporting.
- Reserved data source adapter architecture (`WeChatAdapter`, `TelegramAdapter`, `DiscordAdapter`).
- Local SQLite + FTS5 storage and retrieval engine (contact, time range, keyword/FTS5 full-text, recent N, message surrounding context, conversation statistics, contact deletion cascade).
- Privacy redaction and Prompt Injection guard module.
- Multi-provider `ModelAdapter` layer (`mock`, `openai`, `gemini`, `deepseek`, `anthropic`, `ollama`, `openai_compatible`).
- Lightweight Agent Harness foundation: `ToolRegistry` (with JSON Schema & Pydantic validation), `SkillRegistry` (`SKILL.md` loader), `ContextBuilder` (token-budgeted dynamic context), `AgentLoop` / `AgentRuntime`, `TraceManager`, `PermissionManager`.
- P0 capabilities: Chat Analysis (strictly separating facts, observations, uncertain inferences, suggestions with citations) and AI Reply Assistant (7 styles, anti-AI-cliché constraints, human-in-the-loop).
- Typer + Rich CLI (`import`, `contacts`, `search`, `analyze`, `reply`, `memory`, `summarize`, `chat`) and FastAPI health/query endpoints.
- Synthetic test fixtures, offline baseline eval script, and unit/integration test suite.
