"""Registration of all 13 built-in SocialMind tools with typed Pydantic schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from socialmind.analysis.engine import AnalysisEngine
from socialmind.ingestion.importer import ChatImporter
from socialmind.memory.manager import MemoryManager
from socialmind.retrieval.retriever import SQLiteFTSRetriever
from socialmind.schemas.analysis import ReplyRequest, ReplyStyle
from socialmind.schemas.memory import FactType, MemoryCategory
from socialmind.storage.database import Database
from socialmind.tools.registry import ToolDefinition, ToolRegistry


class ImportMessagesInput(BaseModel):
    file_path: str = Field(..., description="Path to JSONL/JSON/CSV/TXT/Markdown chat export")
    platform: str | None = Field(default=None)
    conversation_id: str | None = Field(default=None)
    conversation_name: str | None = Field(default=None)
    is_group: bool = Field(default=False)
    start_time: str | None = Field(default=None)
    end_time: str | None = Field(default=None)


class SearchMessagesInput(BaseModel):
    contact: str | None = Field(default=None)
    query: str | None = Field(default=None)
    start_time: str | None = Field(default=None)
    end_time: str | None = Field(default=None)
    limit: int = Field(default=30, ge=1, le=200)


class GetRecentMessagesInput(BaseModel):
    contact: str
    limit: int = Field(default=20, ge=1, le=200)


class GetMessageContextInput(BaseModel):
    message_id: str
    before: int = Field(default=5, ge=0, le=50)
    after: int = Field(default=5, ge=0, le=50)


class ContactIdentifierInput(BaseModel):
    contact: str


class UpdateContactMemoryInput(BaseModel):
    contact: str
    category: MemoryCategory
    content: str = Field(..., min_length=1)
    source_message_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    fact_type: FactType = Field(default="fact")


class ExtractFromContactInput(BaseModel):
    contact: str
    limit: int = Field(default=100, ge=1, le=500)


class SearchGroupMessagesInput(BaseModel):
    group: str
    query: str | None = Field(default=None)
    limit: int = Field(default=50, ge=1, le=200)


class GenerateReplyInput(BaseModel):
    contact: str
    latest_message: str
    intent: str = Field(default="自然回应并推进对话")
    style: ReplyStyle = Field(default="自然")
    extra_instructions: str | None = Field(default=None)


class SummarizeConversationInput(BaseModel):
    contact: str
    mode: Literal["dm", "group"] = Field(default="dm")
    days: int = Field(default=30, ge=1, le=365)
    question: str = Field(default="总结我们最近的聊天重点、互动变化与沟通建议。")


def register_builtin_tools(
    registry: ToolRegistry,
    *,
    db: Database,
    importer: ChatImporter,
    retriever: SQLiteFTSRetriever,
    memory_manager: MemoryManager,
    analysis_engine: AnalysisEngine,
) -> None:
    """Register all 13 core SocialMind tools."""
    from socialmind.schemas.message import normalize_timestamp

    registry.register(
        ToolDefinition(
            name="import_messages",
            description="Import chat history from TXT/Markdown/JSON/JSONL/CSV with deduplication.",
            input_schema=ImportMessagesInput,
            is_write=True,
            handler=lambda args: importer.import_file(
                args.file_path,
                platform=args.platform,
                conversation_id=args.conversation_id,
                conversation_name=args.conversation_name,
                is_group=args.is_group,
                start_time=args.start_time,
                end_time=args.end_time,
            ),
        )
    )
    registry.register(
        ToolDefinition(
            name="search_messages",
            description="Search stored messages by contact, keyword (SQLite FTS5), and time range.",
            input_schema=SearchMessagesInput,
            handler=lambda args: retriever.search(
                contact=args.contact,
                query=args.query,
                start_time=normalize_timestamp(args.start_time) if args.start_time else None,
                end_time=normalize_timestamp(args.end_time) if args.end_time else None,
                limit=args.limit,
            ),
        )
    )
    registry.register(
        ToolDefinition(
            name="get_recent_messages",
            description="Fetch the most recent N messages for a contact or group.",
            input_schema=GetRecentMessagesInput,
            handler=lambda args: retriever.get_recent(contact=args.contact, limit=args.limit),
        )
    )
    registry.register(
        ToolDefinition(
            name="get_message_context",
            description="Fetch surrounding messages before and after a specific message_id.",
            input_schema=GetMessageContextInput,
            handler=lambda args: retriever.get_context(
                message_id=args.message_id,
                before=args.before,
                after=args.after,
            ),
        )
    )
    registry.register(
        ToolDefinition(
            name="get_contact_profile",
            description="Get profile metadata and message counts for a contact or group.",
            input_schema=ContactIdentifierInput,
            handler=lambda args: db.get_contact_profile(args.contact),
        )
    )
    registry.register(
        ToolDefinition(
            name="get_contact_memory",
            description="Retrieve traceable long-term memories for a contact.",
            input_schema=ContactIdentifierInput,
            handler=lambda args: memory_manager.get_contact_memories(args.contact),
        )
    )
    registry.register(
        ToolDefinition(
            name="update_contact_memory",
            description="Add or deduplicate-update a long-term memory item and sync its Markdown view.",
            input_schema=UpdateContactMemoryInput,
            is_write=True,
            handler=lambda args: memory_manager.add_or_update_memory(
                contact=args.contact,
                category=args.category,
                content=args.content,
                source_message_ids=args.source_message_ids,
                confidence=args.confidence,
                fact_type=args.fact_type,
            ),
        )
    )
    registry.register(
        ToolDefinition(
            name="get_conversation_statistics",
            description="Compute objective interaction statistics (counts, initiations, reply delays).",
            input_schema=ContactIdentifierInput,
            handler=lambda args: retriever.get_statistics(contact=args.contact),
        )
    )
    registry.register(
        ToolDefinition(
            name="extract_events",
            description="Extract dated events, meetups, and plans from a contact's chat history.",
            input_schema=ExtractFromContactInput,
            handler=lambda args: analysis_engine.extract_events(
                contact=args.contact,
                limit=args.limit,
            ),
        )
    )
    registry.register(
        ToolDefinition(
            name="extract_commitments",
            description="Extract promises, commitments, and pending todos from chat history.",
            input_schema=ExtractFromContactInput,
            handler=lambda args: analysis_engine.extract_commitments(
                contact=args.contact,
                limit=args.limit,
            ),
        )
    )
    registry.register(
        ToolDefinition(
            name="search_group_messages",
            description="Search messages specifically within a group chat.",
            input_schema=SearchGroupMessagesInput,
            handler=lambda args: retriever.search(
                contact=args.group,
                query=args.query,
                is_group=True,
                limit=args.limit,
            ),
        )
    )
    registry.register(
        ToolDefinition(
            name="generate_reply",
            description="Generate natural, non-template reply suggestions for manual user confirmation.",
            input_schema=GenerateReplyInput,
            handler=lambda args: analysis_engine.generate_reply(
                ReplyRequest(
                    contact=args.contact,
                    latest_message=args.latest_message,
                    intent=args.intent,
                    style=args.style,
                    extra_instructions=args.extra_instructions,
                )
            ),
        )
    )
    registry.register(
        ToolDefinition(
            name="summarize_conversation",
            description="Summarize a direct chat (with fact/inference split) or a group chat.",
            input_schema=SummarizeConversationInput,
            handler=lambda args: (
                analysis_engine.summarize_group(group=args.contact)
                if args.mode == "group"
                else analysis_engine.analyze_conversation(
                    contact=args.contact,
                    question=args.question,
                    days=args.days,
                )
            ),
        )
    )
