"""Multi-format chat file parsers: JSONL, JSON, CSV, TXT, and Markdown."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any

from socialmind.adapters.data_sources import get_data_source_adapter
from socialmind.schemas.message import ImportErrorRecord, Message

# Supports lines like:
# [2026-12-01 09:30:00] Alice: 早上好
# 2026-12-01 09:30:00 Alice: 早上好
# - **[2026-12-01 09:30:00] Alice**: 早上好
_LINE_PATTERN = re.compile(
    r"^(?:[-*]\s+)?(?:\*\*)?\[?(?P<ts>\d{4}[-/]\d{2}[-/]\d{2}[ T]\d{2}:\d{2}(?::\d{2})?)\]?\s+"
    r"(?P<sender>[^:：\n*]+?)(?:\*\*)?\s*[:：]\s*(?P<content>.*)$"
)


def detect_format(path: Path) -> str:
    suffix = path.suffix.lower()
    mapping = {
        ".jsonl": "jsonl",
        ".ndjson": "jsonl",
        ".json": "json",
        ".csv": "csv",
        ".txt": "txt",
        ".md": "markdown",
        ".markdown": "markdown",
    }
    if suffix not in mapping:
        raise ValueError(f"Unsupported chat export format: {suffix}")
    return mapping[suffix]


def _normalize_dict_record(
    raw: dict[str, Any],
    *,
    platform: str | None,
    default_conversation_id: str | None,
    default_conversation_name: str | None,
    default_is_group: bool,
) -> Message:
    effective_platform = platform or str(raw.get("platform") or "wechat")
    adapter = get_data_source_adapter(effective_platform)
    msg = adapter.normalize_record(
        raw,
        default_conversation_id=default_conversation_id,
        default_conversation_name=default_conversation_name,
        default_is_group=default_is_group,
    )
    if platform:
        msg.platform = platform
    return msg.ensure_id()


def parse_chat_file(
    path: Path,
    *,
    platform: str | None = None,
    conversation_id: str | None = None,
    conversation_name: str | None = None,
    is_group: bool = False,
) -> tuple[str, list[Message], list[ImportErrorRecord]]:
    """Parse a chat export file into normalized Messages and isolated error records."""
    file_format = detect_format(path)
    default_cid = conversation_id or path.stem
    default_cname = conversation_name or conversation_id or path.stem
    messages: list[Message] = []
    errors: list[ImportErrorRecord] = []

    if file_format == "jsonl":
        with path.open("r", encoding="utf-8-sig") as fh:
            for line_no, line in enumerate(fh, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    raw = json.loads(stripped)
                    if not isinstance(raw, dict):
                        raise ValueError("JSONL line must be a JSON object")
                    messages.append(
                        _normalize_dict_record(
                            raw,
                            platform=platform,
                            default_conversation_id=default_cid,
                            default_conversation_name=default_cname,
                            default_is_group=is_group,
                        )
                    )
                except Exception as exc:
                    errors.append(
                        ImportErrorRecord(
                            line_number=line_no,
                            raw_snippet=stripped[:120],
                            reason=str(exc),
                        )
                    )

    elif file_format == "json":
        raw_text = path.read_text(encoding="utf-8-sig")
        data = json.loads(raw_text)
        records: list[Any]
        if isinstance(data, list):
            records = data
        elif isinstance(data, dict) and isinstance(data.get("messages"), list):
            records = data["messages"]
            if not conversation_name and data.get("name"):
                default_cname = str(data["name"])
            if not conversation_id and data.get("id"):
                default_cid = str(data["id"])
        else:
            raise ValueError(
                "JSON file must be a list of messages or an object with a 'messages' list"
            )

        for idx, item in enumerate(records, start=1):
            try:
                if not isinstance(item, dict):
                    raise ValueError("Record must be a JSON object")
                messages.append(
                    _normalize_dict_record(
                        item,
                        platform=platform,
                        default_conversation_id=default_cid,
                        default_conversation_name=default_cname,
                        default_is_group=is_group,
                    )
                )
            except Exception as exc:
                errors.append(
                    ImportErrorRecord(
                        line_number=idx,
                        raw_snippet=str(item)[:120],
                        reason=str(exc),
                    )
                )

    elif file_format == "csv":
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            for row_no, row in enumerate(reader, start=2):
                cleaned_row = {
                    k.strip(): v.strip() for k, v in row.items() if k is not None and v is not None
                }
                if not any(cleaned_row.values()):
                    continue
                if "is_group" in cleaned_row:
                    cleaned_row["is_group"] = cleaned_row["is_group"].lower() in {
                        "1",
                        "true",
                        "yes",
                    }  # type: ignore[assignment]
                try:
                    messages.append(
                        _normalize_dict_record(
                            cleaned_row,
                            platform=platform,
                            default_conversation_id=default_cid,
                            default_conversation_name=default_cname,
                            default_is_group=is_group,
                        )
                    )
                except Exception as exc:
                    errors.append(
                        ImportErrorRecord(
                            line_number=row_no,
                            raw_snippet=str(cleaned_row)[:120],
                            reason=str(exc),
                        )
                    )

    elif file_format in {"txt", "markdown"}:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        current_cname = default_cname
        for line_no, raw_line in enumerate(lines, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            if file_format == "markdown" and stripped.startswith("#"):
                heading = stripped.lstrip("#").strip()
                if heading and not conversation_name:
                    current_cname = heading
                continue
            match = _LINE_PATTERN.match(stripped)
            if not match:
                errors.append(
                    ImportErrorRecord(
                        line_number=line_no,
                        raw_snippet=stripped[:120],
                        reason="Line did not match '[YYYY-MM-DD HH:MM:SS] Sender: Content' format",
                    )
                )
                continue
            try:
                sender = match.group("sender").strip()
                messages.append(
                    Message(
                        platform=platform or "generic",
                        conversation_id=default_cid,
                        conversation_name=current_cname,
                        is_group=is_group,
                        sender_id=sender,
                        sender_name=sender,
                        timestamp=match.group("ts"),
                        message_type="text",
                        content=match.group("content").strip(),
                    ).ensure_id()
                )
            except Exception as exc:
                errors.append(
                    ImportErrorRecord(
                        line_number=line_no,
                        raw_snippet=stripped[:120],
                        reason=str(exc),
                    )
                )

    return file_format, messages, errors
