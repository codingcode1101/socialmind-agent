"""Privacy-safe contact data exporter with default-on PII redaction."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from socialmind.privacy.redactor import PrivacyRedactor
from socialmind.schemas.message import Message


@dataclass(slots=True)
class ExportReport:
    contact: str
    output_path: str
    file_format: str
    exported_messages: int
    redacted_enabled: bool
    redacted_items_total: int


class PrivacyExporter:
    """Exports stored conversation messages to JSONL or Markdown with optional PII masking."""

    def __init__(self) -> None:
        self.redactor = PrivacyRedactor()

    def export_messages(
        self,
        *,
        contact: str,
        messages: list[Message],
        output_path: Path | str,
        redact: bool = True,
    ) -> ExportReport:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        suffix = out.suffix.lower()
        fmt = "markdown" if suffix in {".md", ".markdown"} else "jsonl"

        total_redacted = 0
        lines: list[str] = []

        if fmt == "markdown":
            lines.append(f"# Exported Chat: {contact}")
            lines.append("")
            if redact:
                lines.append("> Note: PII redaction was applied during export.")
                lines.append("")
            for m in messages:
                content = m.content
                if redact:
                    rr = self.redactor.redact(content)
                    content = rr.text
                    total_redacted += sum(rr.redacted_counts.values())
                lines.append(
                    f"- **[{m.timestamp.isoformat()}] {m.sender_name}** ({m.message_type}): {content}"
                )
            out.write_text("\n".join(lines), encoding="utf-8")
        else:
            for m in messages:
                payload = m.model_dump(mode="json")
                if redact:
                    rr = self.redactor.redact(str(payload.get("content") or ""))
                    payload["content"] = rr.text
                    total_redacted += sum(rr.redacted_counts.values())
                lines.append(json.dumps(payload, ensure_ascii=False))
            out.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

        return ExportReport(
            contact=contact,
            output_path=str(out),
            file_format=fmt,
            exported_messages=len(messages),
            redacted_enabled=redact,
            redacted_items_total=total_redacted,
        )
