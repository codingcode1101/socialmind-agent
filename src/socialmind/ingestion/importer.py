"""Chat import orchestration with time-range filtering, deduplication, and statistics."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from socialmind.ingestion.parsers import parse_chat_file
from socialmind.schemas.message import ImportReport, normalize_timestamp
from socialmind.storage.database import Database


class ChatImporter:
    """Imports normalized chat messages into SQLite with incremental deduplication."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def import_file(
        self,
        file_path: Path | str,
        *,
        platform: str | None = None,
        conversation_id: str | None = None,
        conversation_name: str | None = None,
        is_group: bool = False,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
    ) -> ImportReport:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Chat export file not found: {path}")

        file_format, parsed_messages, errors = parse_chat_file(
            path,
            platform=platform,
            conversation_id=conversation_id,
            conversation_name=conversation_name,
            is_group=is_group,
        )

        start_dt = normalize_timestamp(start_time) if start_time is not None else None
        end_dt = normalize_timestamp(end_time) if end_time is not None else None

        filtered_messages = []
        filtered_out = 0
        for msg in parsed_messages:
            if start_dt and msg.timestamp < start_dt:
                filtered_out += 1
                continue
            if end_dt and msg.timestamp > end_dt:
                filtered_out += 1
                continue
            filtered_messages.append(msg)

        imported_count, duplicate_count, affected = self.db.upsert_messages(filtered_messages)
        report = ImportReport(
            source_path=str(path),
            file_format=file_format,
            total_records=len(parsed_messages) + len(errors),
            imported_count=imported_count,
            duplicate_count=duplicate_count,
            filtered_out_count=filtered_out,
            error_count=len(errors),
            conversations_affected=affected,
            errors=errors,
        )
        self.db.record_import_log(report)
        return report
