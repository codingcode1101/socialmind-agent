"""Chat import orchestration with time-range filtering, media hooks, directory sync, and deduplication."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field

from socialmind.ingestion.media import MediaProcessor, SidecarMediaProcessor
from socialmind.ingestion.parsers import detect_format, parse_chat_file
from socialmind.schemas.message import ImportReport, normalize_timestamp
from socialmind.storage.database import Database

_SUPPORTED_SUFFIXES = {".jsonl", ".ndjson", ".json", ".csv", ".txt", ".md", ".markdown"}


class BatchImportReport(BaseModel):
    """Aggregated report for directory-level incremental imports."""

    directory: str
    files_scanned: int = 0
    files_succeeded: int = 0
    files_failed: int = 0
    total_records: int = 0
    imported_count: int = 0
    duplicate_count: int = 0
    filtered_out_count: int = 0
    error_count: int = 0
    conversations_affected: list[str] = Field(default_factory=list)
    file_reports: list[ImportReport] = Field(default_factory=list)
    failed_files: dict[str, str] = Field(default_factory=dict)


class ChatImporter:
    """Imports normalized chat messages into SQLite with incremental deduplication."""

    def __init__(
        self,
        db: Database,
        *,
        media_processor: MediaProcessor | None = None,
    ) -> None:
        self.db = db
        self.media_processor = media_processor or SidecarMediaProcessor()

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
            enriched = self.media_processor.process(msg, base_dir=path.parent)
            filtered_messages.append(enriched)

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

    def import_directory(
        self,
        directory_path: Path | str,
        *,
        platform: str | None = "wechat",
        recursive: bool = True,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
    ) -> BatchImportReport:
        """Incrementally import all supported chat export files in a directory."""
        root = Path(directory_path)
        if not root.is_dir():
            raise NotADirectoryError(f"Export directory not found: {root}")

        candidates = sorted(
            p
            for p in (root.rglob("*") if recursive else root.glob("*"))
            if p.is_file() and p.suffix.lower() in _SUPPORTED_SUFFIXES
        )

        batch = BatchImportReport(directory=str(root), files_scanned=len(candidates))
        affected_set: set[str] = set()

        for file_path in candidates:
            try:
                detect_format(file_path)
                rep = self.import_file(
                    file_path,
                    platform=platform,
                    start_time=start_time,
                    end_time=end_time,
                )
                batch.files_succeeded += 1
                batch.total_records += rep.total_records
                batch.imported_count += rep.imported_count
                batch.duplicate_count += rep.duplicate_count
                batch.filtered_out_count += rep.filtered_out_count
                batch.error_count += rep.error_count
                affected_set.update(rep.conversations_affected)
                batch.file_reports.append(rep)
            except Exception as exc:
                batch.files_failed += 1
                batch.failed_files[str(file_path)] = str(exc)

        batch.conversations_affected = sorted(affected_set)
        return batch
