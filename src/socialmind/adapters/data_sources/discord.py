"""Reserved DiscordChatExporter JSON adapter."""

from __future__ import annotations

from typing import Any

from socialmind.adapters.data_sources.base import DataSourceAdapter
from socialmind.schemas.message import Message


class DiscordAdapter(DataSourceAdapter):
    """Maps DiscordChatExporter JSON records into unified Message."""

    platform = "discord"

    def normalize_record(
        self,
        raw: dict[str, Any],
        *,
        default_conversation_id: str | None = None,
        default_conversation_name: str | None = None,
        default_is_group: bool = True,
    ) -> Message:
        author = raw.get("author") or {}
        sender_name = str(
            author.get("nickname") or author.get("name") or raw.get("sender_name") or "Unknown"
        )
        sender_id = str(author.get("id") or raw.get("sender_id") or sender_name)
        conv_id = str(raw.get("conversation_id") or default_conversation_id or "discord_channel")
        ts = raw.get("timestamp")
        if ts is None:
            raise ValueError("Missing timestamp in Discord record")

        ref = raw.get("reference") or {}
        attachments = raw.get("attachments") or []
        attachment_path = (
            attachments[0].get("url") if attachments and isinstance(attachments[0], dict) else None
        )

        return Message(
            message_id=str(raw.get("id") or raw.get("message_id") or ""),
            platform=self.platform,
            conversation_id=conv_id,
            conversation_name=str(
                raw.get("conversation_name") or default_conversation_name or conv_id
            ),
            is_group=bool(raw.get("is_group", default_is_group)),
            sender_id=sender_id,
            sender_name=sender_name,
            timestamp=ts,
            message_type=str(raw.get("type") or "text"),
            content=str(raw.get("content") or ""),
            reply_to=str(ref.get("messageId")) if ref.get("messageId") else None,
            attachment_path=attachment_path,
            metadata={"source": "discord_export"},
        ).ensure_id()
