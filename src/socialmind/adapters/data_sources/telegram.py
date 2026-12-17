"""Reserved Telegram Desktop JSON export adapter."""

from __future__ import annotations

from typing import Any

from socialmind.adapters.data_sources.base import DataSourceAdapter
from socialmind.schemas.message import Message


class TelegramAdapter(DataSourceAdapter):
    """Maps Telegram Desktop JSON message objects into unified Message."""

    platform = "telegram"

    def normalize_record(
        self,
        raw: dict[str, Any],
        *,
        default_conversation_id: str | None = None,
        default_conversation_name: str | None = None,
        default_is_group: bool = False,
    ) -> Message:
        text_field = raw.get("text", "")
        if isinstance(text_field, list):
            parts = [p["text"] if isinstance(p, dict) else str(p) for p in text_field]
            content = "".join(parts)
        else:
            content = str(text_field)

        conv_id = str(raw.get("conversation_id") or default_conversation_id or "telegram_chat")
        sender_name = str(raw.get("from") or raw.get("sender_name") or "Unknown")
        sender_id = str(raw.get("from_id") or raw.get("sender_id") or sender_name)
        ts = raw.get("date_unixtime") or raw.get("date") or raw.get("timestamp")
        if ts is None:
            raise ValueError("Missing date/timestamp in Telegram record")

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
            content=content,
            reply_to=str(raw["reply_to_message_id"]) if raw.get("reply_to_message_id") else None,
            attachment_path=raw.get("file") or raw.get("photo"),
            metadata={"source": "telegram_export"},
        ).ensure_id()
