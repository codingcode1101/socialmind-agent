"""WeChat 4.x export adapter (compatible with Moect, WeFlow, wechat-chat-export schemas)."""

from __future__ import annotations

from typing import Any

from socialmind.adapters.data_sources.base import DataSourceAdapter
from socialmind.schemas.message import Message


class WeChatAdapter(DataSourceAdapter):
    """Maps common WeChat exporter JSON/JSONL/CSV fields to unified Message."""

    platform = "wechat"

    def normalize_record(
        self,
        raw: dict[str, Any],
        *,
        default_conversation_id: str | None = None,
        default_conversation_name: str | None = None,
        default_is_group: bool = False,
    ) -> Message:
        conv_id = str(
            raw.get("conversation_id")
            or raw.get("talker")
            or raw.get("chat_id")
            or raw.get("room_id")
            or default_conversation_id
            or "wechat_unknown"
        )
        is_group = bool(
            raw.get("is_group")
            if raw.get("is_group") is not None
            else ("@chatroom" in conv_id or default_is_group)
        )
        conv_name = (
            raw.get("conversation_name")
            or raw.get("talker_name")
            or raw.get("room_name")
            or default_conversation_name
            or conv_id
        )
        sender_name = str(
            raw.get("sender_name")
            or raw.get("sender")
            or raw.get("nickname")
            or ("Me" if raw.get("is_sender") in (1, True, "1", "true") else "Unknown")
        )
        sender_id = str(raw.get("sender_id") or raw.get("wxid") or sender_name)
        ts = (
            raw.get("timestamp")
            or raw.get("create_time")
            or raw.get("CreateTime")
            or raw.get("time")
            or raw.get("StrTime")
        )
        if ts is None:
            raise ValueError("Missing timestamp field in WeChat record")

        msg_type = str(raw.get("message_type") or raw.get("type_name") or raw.get("type") or "text")
        content = str(raw.get("content") or raw.get("StrContent") or raw.get("text") or "")
        msg_id = str(raw.get("message_id") or raw.get("msg_svr_id") or raw.get("id") or "")

        known_keys = {
            "message_id",
            "msg_svr_id",
            "id",
            "platform",
            "conversation_id",
            "talker",
            "chat_id",
            "room_id",
            "conversation_name",
            "talker_name",
            "room_name",
            "is_group",
            "sender_id",
            "wxid",
            "sender_name",
            "sender",
            "nickname",
            "timestamp",
            "create_time",
            "CreateTime",
            "time",
            "StrTime",
            "message_type",
            "type_name",
            "type",
            "content",
            "StrContent",
            "text",
            "reply_to",
            "attachment_path",
            "metadata",
        }
        extra = {k: v for k, v in raw.items() if k not in known_keys}
        if isinstance(raw.get("metadata"), dict):
            extra.update(raw["metadata"])

        return Message(
            message_id=msg_id,
            platform=str(raw.get("platform") or self.platform),
            conversation_id=conv_id,
            conversation_name=str(conv_name),
            is_group=is_group,
            sender_id=sender_id,
            sender_name=sender_name,
            timestamp=ts,
            message_type=msg_type,
            content=content,
            reply_to=raw.get("reply_to"),
            attachment_path=raw.get("attachment_path"),
            metadata=extra,
        ).ensure_id()
