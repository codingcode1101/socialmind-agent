"""Agent Runtime: wires storage, retrieval, memory, analytics, skills, tools, models, and agent loop."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from socialmind.adapters.models.base import ModelAdapter, create_model_adapter
from socialmind.agent.context_builder import ContextBuilder
from socialmind.agent.loop import AgentLoop
from socialmind.agent.state import (
    AgentState,
    PermissionManager,
    TraceManager,
    WorkingMemorySession,
)
from socialmind.analysis.engine import AnalysisEngine
from socialmind.analysis.interaction import InteractionAnalyzer, InteractionReport
from socialmind.config.settings import Settings, get_settings
from socialmind.ingestion.importer import ChatImporter
from socialmind.memory.extractor import MemoryExtractionReport
from socialmind.memory.manager import MemoryManager
from socialmind.retrieval.retriever import SQLiteFTSRetriever
from socialmind.skills.registry import SkillRegistry
from socialmind.storage.database import Database
from socialmind.tools.builtin import register_builtin_tools
from socialmind.tools.registry import ToolRegistry


class AgentRuntime:
    """Top-level facade wiring all SocialMind modules together."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        model: ModelAdapter | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.settings.ensure_directories()

        self.db = Database(self.settings.db_path)
        self.importer = ChatImporter(self.db)
        self.retriever = SQLiteFTSRetriever(self.db)
        self.memory_manager = MemoryManager(self.db, self.settings.memory_dir)
        self.context_builder = ContextBuilder(max_tokens=self.settings.max_context_tokens)
        self.model = model or create_model_adapter(self.settings)
        self.analysis_engine = AnalysisEngine(
            retriever=self.retriever,
            memory_manager=self.memory_manager,
            context_builder=self.context_builder,
            model=self.model,
        )
        self.interaction_analyzer = InteractionAnalyzer()
        self.permissions = PermissionManager(allow_writes=True)
        self.tools = ToolRegistry(permission_manager=self.permissions)
        register_builtin_tools(
            self.tools,
            db=self.db,
            importer=self.importer,
            retriever=self.retriever,
            memory_manager=self.memory_manager,
            analysis_engine=self.analysis_engine,
        )
        self.skills = SkillRegistry(self.settings.skills_dir)
        self.trace_manager = TraceManager(self.settings.trace_dir)
        self.loop = AgentLoop(
            model=self.model,
            tools=self.tools,
            trace_manager=self.trace_manager,
            skills=self.skills,
        )

    def create_session(self, active_contact: str | None = None) -> WorkingMemorySession:
        """Create a multi-turn working memory session for interactive chat."""
        return WorkingMemorySession(active_contact=active_contact)

    def chat(
        self,
        user_query: str,
        *,
        active_contact: str | None = None,
        session: WorkingMemorySession | None = None,
        require_write_approval: Callable[[str, dict[str, Any]], bool] | None = None,
    ) -> AgentState:
        """Process a natural language turn through the Agent Loop."""
        contacts = [c.display_name for c in self.retriever.list_contacts()]
        return self.loop.run(
            user_query,
            active_contact=active_contact,
            known_contacts=contacts,
            session=session,
            require_write_approval=require_write_approval,
        )

    def extract_contact_memory(self, contact: str, limit: int = 200) -> MemoryExtractionReport:
        """Incrementally extract non-sensitive long-term memories from a contact's messages."""
        messages = self.retriever.get_recent(contact=contact, limit=limit)
        return self.memory_manager.extract_from_messages(contact=contact, messages=messages)

    def analyze_interaction(self, contact: str, limit: int = 5000) -> InteractionReport:
        """Compute objective interaction analytics report for a contact."""
        messages = self.retriever.search(contact=contact, limit=limit)
        return self.interaction_analyzer.analyze(contact=contact, messages=messages)

    def delete_contact(self, contact: str) -> dict[str, object]:
        """Delete a contact along with all messages, FTS5 entries, memories, and Markdown views."""
        result = self.db.delete_contact_cascade(contact)
        if result.get("deleted") and result.get("conversation_id"):
            self.memory_manager.remove_contact_markdown(str(result["conversation_id"]))
        return result

    def close(self) -> None:
        """Release underlying database resources."""
        self.db.close()
