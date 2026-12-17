"""Lightweight FastAPI HTTP interface for SocialMind Agent."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from socialmind import __version__
from socialmind.agent.runtime import AgentRuntime
from socialmind.schemas.analysis import ReplyRequest


class ChatQueryPayload(BaseModel):
    query: str
    active_contact: str | None = None


def create_app(runtime: AgentRuntime | None = None) -> FastAPI:
    app = FastAPI(title="SocialMind Agent API", version=__version__)
    rt = runtime or AgentRuntime()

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

    @app.get("/skills")
    def list_skills() -> list[dict]:
        return [
            {"name": s.name, "description": s.description, "path": str(s.path)}
            for s in rt.skills.list_skills()
        ]

    @app.get("/contacts/{contact}/interaction")
    def contact_interaction(contact: str) -> dict:
        return rt.analyze_interaction(contact).model_dump(mode="json")

    @app.get("/contacts/{contact}/memory")
    def get_contact_memory(contact: str) -> list[dict]:
        return [m.model_dump(mode="json") for m in rt.memory_manager.get_contact_memories(contact)]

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
        contact: str | None = None, query: str | None = None, limit: int = 20
    ) -> list[dict]:
        return [
            m.model_dump(mode="json")
            for m in rt.retriever.search(contact=contact, query=query, limit=limit)
        ]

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
            "answer": state.final_answer,
            "steps": len(state.steps),
        }

    return app


app = create_app()
