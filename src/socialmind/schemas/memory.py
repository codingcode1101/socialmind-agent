"""Memory schemas for contact long-term memory, episodic memory, and user memory."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

MemoryCategory = Literal[
    "basic_info",
    "interest",
    "communication_preference",
    "event",
    "commitment",
    "shared_topic",
    "summary",
    "todo",
]

FactType = Literal["fact", "inference"]


class MemoryItem(BaseModel):
    """A single traceable long-term memory entry for a contact."""

    memory_id: str = Field(default_factory=lambda: f"mem_{uuid4().hex[:12]}")
    conversation_id: str
    category: MemoryCategory
    content: str = Field(..., min_length=1)
    source_message_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    fact_type: FactType = Field(default="fact")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
