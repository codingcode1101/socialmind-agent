"""FastAPI HTTP server and embedded Local-First Web UI for SocialMind Agent."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from socialmind import __version__
from socialmind.agent.runtime import AgentRuntime
from socialmind.schemas.analysis import ReplyRequest

_STATIC_DIR = Path(__file__).parent / "static"


class ChatQueryPayload(BaseModel):
    query: str
    active_contact: str | None = None


class AnalyzePayload(BaseModel):
    contact: str
    days: int = 30
    question: str = "总结我们最近的聊天内容、互动变化与可改进的沟通习惯。"


class SummarizePayload(BaseModel):
    group: str
    limit: int = 100


class AddMemoryPayload(BaseModel):
    category: str = "shared_topic"
    content: str
    fact_type: str = "fact"
    confidence: float = 0.9


def create_app(runtime: AgentRuntime | None = None) -> FastAPI:
    app = FastAPI(title="SocialMind Agent API", version=__version__)
    rt = runtime or AgentRuntime()

    @app.get("/", include_in_schema=False)
    def serve_ui() -> FileResponse:
        index_file = _STATIC_DIR / "index.html"
        if not index_file.is_file():
            raise HTTPException(status_code=404, detail="Web UI assets not found")
        return FileResponse(index_file)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {
            "status": "ok",
            "version": __version__,
            "model_provider": rt.settings.model_provider,
        }

    @app.get("/contacts")
    def list_contacts() -> list[dict]:
        return [c.model_dump(mode="json") for c in rt.retriever.list_contacts()]

    @app.delete("/contacts/{contact}")
    def delete_contact(contact: str) -> dict:
        res = rt.delete_contact(contact)
        if not res.get("deleted"):
            raise HTTPException(status_code=404, detail=f"Contact not found: {contact}")
        return res

    @app.get("/contacts/{contact}/messages")
    def get_contact_messages(
        contact: str, query: str | None = None, limit: int = 100
    ) -> list[dict]:
        return [
            m.model_dump(mode="json")
            for m in rt.retriever.search(contact=contact, query=query, limit=limit)
        ]

    @app.get("/skills")
    def list_skills() -> list[dict]:
        return [
            {"name": s.name, "description": s.description, "path": str(s.path)}
            for s in rt.skills.list_skills()
        ]

    @app.get("/tools/mcp")
    def list_mcp_tools() -> list[dict]:
        """Expose registered tools in MCP-compatible schema format."""
        return [t.to_mcp_schema() for t in rt.tools.list_tools()]

    @app.get("/contacts/{contact}/interaction")
    def contact_interaction(contact: str) -> dict:
        return rt.analyze_interaction(contact).model_dump(mode="json")

    @app.get("/contacts/{contact}/memory")
    def get_contact_memory(contact: str) -> list[dict]:
        return [m.model_dump(mode="json") for m in rt.memory_manager.get_contact_memories(contact)]

    @app.post("/contacts/{contact}/memory")
    def add_contact_memory(contact: str, payload: AddMemoryPayload) -> dict:
        try:
            saved = rt.memory_manager.add_or_update_memory(
                contact=contact,
                category=payload.category,  # type: ignore[arg-type]
                content=payload.content,
                confidence=payload.confidence,
                fact_type=payload.fact_type,  # type: ignore[arg-type]
            )
            return saved.model_dump(mode="json")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/contacts/{contact}/memory/extract")
    def extract_contact_memory(contact: str) -> dict:
        rep = rt.extract_contact_memory(contact)
        return {
            "contact": rep.contact,
            "scanned_messages": rep.scanned_messages,
            "extracted_count": rep.extracted_count,
            "deduplicated_count": rep.deduplicated_count,
            "skipped_sensitive_count": rep.skipped_sensitive_count,
        }

    @app.get("/messages/search")
    def search_messages(
        contact: str | None = None,
        query: str | None = None,
        limit: int = 20,
    ) -> list[dict]:
        return [
            m.model_dump(mode="json")
            for m in rt.retriever.search(contact=contact, query=query, limit=limit)
        ]

    @app.post("/analyze")
    def analyze(payload: AnalyzePayload) -> dict:
        return rt.analysis_engine.analyze_conversation(
            contact=payload.contact,
            question=payload.question,
            days=payload.days,
        ).model_dump(mode="json")

    @app.post("/summarize")
    def summarize_group(payload: SummarizePayload) -> dict:
        return rt.analysis_engine.summarize_group(
            group=payload.group,
            limit=payload.limit,
        ).model_dump(mode="json")

    @app.post("/reply")
    def reply(req: ReplyRequest) -> dict:
        return rt.analysis_engine.generate_reply(req).model_dump(mode="json")

    @app.post("/chat")
    def agent_chat(payload: ChatQueryPayload) -> dict:
        if not payload.query.strip():
            raise HTTPException(status_code=400, detail="query cannot be empty")
        state = rt.chat(payload.query, active_contact=payload.active_contact)
        return {
            "run_id": state.run_id,
            "status": state.status,
            "active_contact": state.active_contact,
            "matched_skill": state.matched_skill,
            "answer": state.final_answer,
            "steps": len(state.steps),
            "elapsed_ms": round(state.elapsed_ms, 1),
        }

    return app


app = create_app()
