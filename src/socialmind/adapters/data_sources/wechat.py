"""WeChat 4.x export adapter supporting Moect, WeFlow, and wechat-chat-export schemas.

Handles rich message types: text, image, voice (with transcript), video, link, file,
quote/reply, merged forward, and system/revoked notices. Never touches WeChat keys or
live process memory — consumes exported files only.
"""

from __future__ import annotations

from typing import Any

from socialmind.adapters.data_sources.base import DataSourceAdapter
from socialmind.schemas.message import Message

# Standard WeChat numeric message type mapping
_WECHAT_NUMERIC_TYPES: dict[str, str] = {
    "1": "text",
    "3": "image",
    "34": "voice",
    "43": "video",
    "47": "emoji",
    "49": "link",
    "10000": "system",
    "10002": "system",
}

_TYPE_ALIASES: dict[str, str] = {
    "text": "text",
    "文本": "text",
    "image": "image",
    "img": "image",
    "图片": "image",
    "voice": "voice",
    "audio": "voice",
    "语音": "voice",
    "video": "video",
    "视频": "video",
    "emoji": "emoji",
    "sticker": "emoji",
    "表情": "emoji",
    "link": "link",
    "url": "link",
    "链接": "link",
    "小程序": "link",
    "file": "file",
    "文件": "file",
    "quote": "quote",
    "reply": "quote",
    "引用": "quote",
    "引用回复": "quote",
    "forward": "forward",
    "合并转发": "forward",
    "system": "system",
    "revoked": "system",
    "撤回": "system",
    "系统消息": "system",
}


def detect_wechat_exporter(raw: dict[str, Any]) -> str:
    """Identify which WeChat 4.x exporter format a record most closely matches."""
    if any(k in raw for k in ("msg_svr_id", "StrContent", "CreateTime", "talker")):
        return "moect"
    if any(k in raw for k in ("sessionId", "sessionName", "quotedMessage")):
        return "weflow"
    if any(k in raw for k in ("chat_name", "msg_type", "voice_text", "transcript")):
        return "wechat_chat_export"
    return "generic_wechat"


def normalize_wechat_message_type(raw_type: Any, raw: dict[str, Any]) -> str:
    """Normalize numeric or localized WeChat message types into canonical types."""
    s = str(raw_type or "").strip().lower()
    if s in _WECHAT_NUMERIC_TYPES:
        mapped = _WECHAT_NUMERIC_TYPES[s]
    elif s in _TYPE_ALIASES:
        mapped = _TYPE_ALIASES[s]
    else:
        mapped = s or "text"

    # Refine type 49 / generic records when explicit quote, file, or voice fields exist
    if raw.get("quotedMessage") or raw.get("refer_msg"):
        return "quote"
    if raw.get("voice_text") or raw.get("transcript"):
        return "voice"
    if mapped == "link" and (raw.get("file_name") or raw.get("file_path")):
        return "file"
    return mapped


class WeChatAdapter(DataSourceAdapter):
    """Maps Moect, WeFlow, and wechat-chat-export JSON/JSONL/CSV records to unified Message."""

    platform = "wechat"

    def normalize_record(
        self,
        raw: dict[str, Any],
        *,
        default_conversation_id: str | None = None,
        default_conversation_name: str | None = None,
        default_is_group: bool = False,
    ) -> Message:
        exporter = detect_wechat_exporter(raw)

        conv_id = str(
            raw.get("conversation_id")
            or raw.get("talker")
            or raw.get("sessionId")
            or raw.get("chat_id")
            or raw.get("room_id")
            or raw.get("chat_name")
            or default_conversation_id
            or "wechat_unknown"
        )
        is_group = bool(
            raw.get("is_group")
            if raw.get("is_group") is not None
            else (
                "@chatroom" in conv_id
                or bool(raw.get("room_name"))
                or bool(raw.get("isGroup"))
                or default_is_group
            )
        )
        conv_name = str(
            raw.get("conversation_name")
            or raw.get("talker_name")
            or raw.get("sessionName")
            or raw.get("room_name")
            or raw.get("chat_name")
            or default_conversation_name
            or conv_id
        )

        is_self = raw.get("is_sender") in (1, True, "1", "true") or raw.get("isSelf") is True
        sender_name = str(
            raw.get("sender_name")
            or raw.get("senderName")
            or raw.get("sender")
            or raw.get("nickname")
            or ("Me" if is_self else "Unknown")
        )
        sender_id = str(
            raw.get("sender_id") or raw.get("senderId") or raw.get("wxid") or sender_name
        )

        ts = (
            raw.get("timestamp")
            or raw.get("create_time")
            or raw.get("CreateTime")
            or raw.get("time")
            or raw.get("StrTime")
        )
        if ts is None:
            raise ValueError("Missing timestamp field in WeChat record")

        msg_type = normalize_wechat_message_type(
            raw.get("message_type")
            or raw.get("type_name")
            or raw.get("msg_type")
            or raw.get("type"),
            raw,
        )

        # Attachment / media path extraction
        media_obj = raw.get("media") if isinstance(raw.get("media"), dict) else {}
        attachment_path = (
            raw.get("attachment_path")
            or raw.get("media_path")
            or raw.get("file_path")
            or raw.get("attachment")
            or media_obj.get("path")
        )
        if attachment_path is not None:
            attachment_path = str(attachment_path)

        # Quote / reply-to extraction
        quote_obj = raw.get("quotedMessage") or raw.get("refer_msg")
        reply_to = raw.get("reply_to")
        quoted_content: str | None = None
        if isinstance(quote_obj, dict):
            reply_to = reply_to or quote_obj.get("message_id") or quote_obj.get("id")
            quoted_content = (
                str(quote_obj.get("content") or quote_obj.get("text") or "").strip() or None
            )
        if reply_to is not None:
            reply_to = str(reply_to)

        # Build rich searchable content for non-text message types
        base_content = str(
            raw.get("content") or raw.get("StrContent") or raw.get("text") or ""
        ).strip()
        content = self._enrich_content(
            msg_type=msg_type,
            base_content=base_content,
            raw=raw,
            attachment_path=attachment_path,
            quoted_content=quoted_content,
        )

        msg_id = str(raw.get("message_id") or raw.get("msg_svr_id") or raw.get("id") or "")

        extra: dict[str, Any] = {"exporter_format": exporter}
        if quoted_content:
            extra["quoted_content"] = quoted_content
        if raw.get("url"):
            extra["url"] = str(raw["url"])
        if raw.get("voice_duration") or media_obj.get("duration"):
            extra["voice_duration"] = raw.get("voice_duration") or media_obj.get("duration")
        if raw.get("ocr_text"):
            extra["ocr_text"] = str(raw["ocr_text"])
        if isinstance(raw.get("metadata"), dict):
            extra.update(raw["metadata"])

        return Message(
            message_id=msg_id,
            platform=str(raw.get("platform") or self.platform),
            conversation_id=conv_id,
            conversation_name=conv_name,
            is_group=is_group,
            sender_id=sender_id,
            sender_name=sender_name,
            timestamp=ts,
            message_type=msg_type,
            content=content,
            reply_to=reply_to,
            attachment_path=attachment_path,
            metadata=extra,
        ).ensure_id()

    @staticmethod
    def _enrich_content(
        *,
        msg_type: str,
        base_content: str,
        raw: dict[str, Any],
        attachment_path: str | None,
        quoted_content: str | None,
    ) -> str:
        if msg_type == "voice":
            transcript = str(raw.get("voice_text") or raw.get("transcript") or base_content).strip()
            if transcript:
                return f"[语音转文字] {transcript}"
            return f"[语音消息: {attachment_path or '未转写'}]"

        if msg_type == "image":
            ocr = str(raw.get("ocr_text") or raw.get("caption") or "").strip()
            if ocr:
                return f"[图片内容] {ocr}"
            if base_content and not base_content.startswith("[图片"):
                return f"[图片] {base_content}"
            return base_content or f"[图片: {attachment_path or 'image'}]"

        if msg_type == "video":
            return base_content or f"[视频: {attachment_path or 'video'}]"

        if msg_type == "link":
            title = str(raw.get("title") or base_content or "分享链接").strip()
            url = str(raw.get("url") or "").strip()
            return (
                f"[链接] {title} {url}".strip() if url and url not in title else f"[链接] {title}"
            )

        if msg_type == "file":
            fname = str(raw.get("file_name") or attachment_path or base_content or "文件").strip()
            return f"[文件] {fname}"

        if msg_type == "quote" and quoted_content:
            return f"{base_content}（引用：{quoted_content[:60]}）".strip()

        if msg_type == "system":
            return (
                f"[系统消息] {base_content}"
                if base_content and not base_content.startswith("[系统")
                else (base_content or "[系统消息]")
            )

        return base_content
