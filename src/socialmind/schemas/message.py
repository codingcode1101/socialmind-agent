"""Core message, contact, import, and conversation statistics schemas."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


def normalize_timestamp(value: datetime | str | int | float) -> datetime:
    """Normalize timestamps to timezone-aware UTC datetimes."""
    if isinstance(value, (int, float)):
        # Heuristic: milliseconds vs seconds
        ts = value / 1000.0 if value > 1e11 else float(value)
        return datetime.fromtimestamp(ts, tz=UTC)
    if isinstance(value, str):
        cleaned = value.strip().replace("Z", "+00:00")
        for fmt in (None, "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                dt = (
                    datetime.fromisoformat(cleaned)
                    if fmt is None
                    else datetime.strptime(cleaned, fmt)
                )
                return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
            except ValueError:
                continue
        raise ValueError(f"Unsupported timestamp format: {value!r}")
    if isinstance(value, datetime):
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    raise ValueError(f"Unsupported timestamp type: {type(value)!r}")


def build_deterministic_message_id(
    platform: str,
    conversation_id: str,
    sender_id: str,
    timestamp: datetime,
    content: str,
) -> str:
    """Create a deterministic message ID for idempotent incremental imports."""
    payload = f"{platform}|{conversation_id}|{sender_id}|{timestamp.isoformat()}|{content}"
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]
    return f"msg_{digest}"


class Message(BaseModel):
    """Unified message data model across all platforms and import formats."""

    message_id: str = Field(default="", description="Unique message identifier")
    platform: str = Field(
        default="generic", description="Source platform (wechat/telegram/discord/generic)"
    )
    conversation_id: str = Field(
        ..., min_length=1, description="Conversation or contact identifier"
    )
    conversation_name: str | None = Field(
        default=None, description="Human-readable conversation name"
    )
    is_group: bool = Field(
        default=False, description="Whether this message belongs to a group chat"
    )
    sender_id: str = Field(..., min_length=1, description="Sender unique identifier")
    sender_name: str = Field(..., min_length=1, description="Sender display name")
    timestamp: datetime = Field(..., description="UTC timestamp of the message")
    message_type: str = Field(default="text", description="text/image/voice/link/file/system")
    content: str = Field(default="", description="Message text or media placeholder")
    reply_to: str | None = Field(default=None, description="Referenced parent message_id")
    attachment_path: str | None = Field(default=None, description="Local attachment path")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Platform-specific metadata")

    @field_validator("timestamp", mode="before")
    @classmethod
    def _parse_timestamp(cls, v: Any) -> datetime:
        return normalize_timestamp(v)

    def ensure_id(self) -> Message:
        """Populate message_id deterministically if empty."""
        if not self.message_id.strip():
            self.message_id = build_deterministic_message_id(
                platform=self.platform,
                conversation_id=self.conversation_id,
                sender_id=self.sender_id,
                timestamp=self.timestamp,
                content=self.content,
            )
        return self


class ContactProfile(BaseModel):
    """Summary profile of a contact or group conversation."""

    conversation_id: str
    display_name: str
    platform: str = "generic"
    is_group: bool = False
    message_count: int = 0
    first_message_at: datetime | None = None
    last_message_at: datetime | None = None
    aliases: list[str] = Field(default_factory=list)


class ImportErrorRecord(BaseModel):
    """Details of a single malformed row or record encountered during import."""

    line_number: int | None = None
    raw_snippet: str = ""
    reason: str


class ImportReport(BaseModel):
    """Structured report produced after an import operation."""

    source_path: str
    file_format: str
    total_records: int = 0
    imported_count: int = 0
    duplicate_count: int = 0
    filtered_out_count: int = 0
    error_count: int = 0
    conversations_affected: list[str] = Field(default_factory=list)
    errors: list[ImportErrorRecord] = Field(default_factory=list)


class ConversationStatistics(BaseModel):
    """Objective statistics computed from stored chat history."""

    conversation_id: str
    display_name: str
    is_group: bool = False
    total_messages: int = 0
    date_range_start: datetime | None = None
    date_range_end: datetime | None = None
    messages_by_sender: dict[str, int] = Field(default_factory=dict)
    avg_length_by_sender: dict[str, float] = Field(default_factory=dict)
    initiated_sessions_by_sender: dict[str, int] = Field(default_factory=dict)
    median_reply_seconds_by_sender: dict[str, float] = Field(default_factory=dict)
    daily_message_counts: dict[str, int] = Field(default_factory=dict)
    top_keywords: list[str] = Field(default_factory=list)
