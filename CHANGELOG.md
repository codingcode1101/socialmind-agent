# Changelog

All notable changes to SocialMind Agent will be documented in this file.

## [0.4.0] - 2026-12-17

### Added (Phase 4 — Productization)
- Embedded zero-CDN Local-First Web UI served at `/` (`src/socialmind/api/static/index.html`) with contact list, FTS5 message explorer, objective social interaction dashboard, 4-part chat analysis, 7-style AI reply assistant, contact memory manager, group summary, and interactive Agent chat.
- Extended FastAPI REST API (`/`, `/analyze`, `/summarize`, `/contacts/{contact}/messages`, `POST /contacts/{contact}/memory`, `DELETE /contacts/{contact}`, `/tools/mcp`) and `socialmind serve` CLI command (localhost-only by default).
- Local-First Docker deployment (`Dockerfile`, `.dockerignore`, `docker-compose.yml` with non-root user, `127.0.0.1:8000` binding, `./data:/app/data` mount, and `/health` healthcheck).
- Upgraded GitHub Actions CI with `docker-build` and `docker compose config` validation.

## [0.3.0] - 2026-12-17

### Added (Phase 3 — WeChat 4.x Integration & Privacy Export)
- Enhanced `WeChatAdapter` with automatic exporter format detection (`Moect`, `WeFlow`, `wechat-chat-export`) and rich message type normalization (text, image+OCR, voice+transcript, video, link/mini-program, file, quote/reply, system/revoked).
- Pluggable `MediaProcessor` interface with `SidecarMediaProcessor` for local sidecar `.txt` voice transcripts and image descriptions.
- Directory-level incremental batch import (`ChatImporter.import_directory` & `socialmind import-dir`) plus full Windows UTF-8 BOM / CRLF compatibility across all 5 file parsers.
- Privacy-safe exporter (`PrivacyExporter` & `socialmind export`) with default-on PII redaction, and `socialmind wechat-guide` CLI command.
- Synthetic Windows WeChat 4.x exporter fixtures (`examples/wechat_moect_sample.jsonl`, `examples/wechat_weflow_sample.json`) and Phase 3 test suite.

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
