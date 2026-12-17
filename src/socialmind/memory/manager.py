"""Hybrid Memory Manager: SQLite as Single Source of Truth + Markdown human-readable views."""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from socialmind.memory.extractor import MemoryExtractionReport, MemoryExtractor
from socialmind.schemas.memory import FactType, MemoryCategory, MemoryItem
from socialmind.schemas.message import Message
from socialmind.storage.database import Database

_VALID_CATEGORIES: set[str] = {
    "basic_info",
    "interest",
    "communication_preference",
    "event",
    "commitment",
    "shared_topic",
    "summary",
    "todo",
}

_MD_LINE_RE = re.compile(
    r"^-\s+\[(?P<fact_type>fact|inference)\s*\|\s*conf=(?P<conf>[0-9.]+)"
    r"(?:\s*\|\s*id=(?P<mid>[^\]]+))?\]\s*(?P<content>.+?)"
    r"(?:\s+_\(src:\s*(?P<src>[^)]+)\)_)?$"
)


def _safe_filename(identifier: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\u4e00-\u9fff-]+", "_", identifier).strip("_") or "contact"


class MemoryManager:
    """Manages Contact Memory, User Memory, and Episodic Memory with Markdown view sync."""

    def __init__(self, db: Database, memory_dir: Path) -> None:
        self.db = db
        self.memory_dir = Path(memory_dir)
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.extractor = MemoryExtractor()

    def get_contact_memories(self, contact: str) -> list[MemoryItem]:
        return self.db.list_contact_memories(contact)

    def add_or_update_memory(
        self,
        *,
        contact: str,
        category: MemoryCategory,
        content: str,
        source_message_ids: list[str] | None = None,
        confidence: float = 0.85,
        fact_type: FactType = "fact",
        allow_sensitive: bool = False,
    ) -> MemoryItem:
        if not allow_sensitive and self.extractor.contains_sensitive_pii(content):
            raise ValueError(
                "Refused to store sensitive personal information in long-term memory. "
                "Remove PII or explicitly override if intended."
            )
        conv_id = self.db.resolve_conversation_id(contact) or contact
        item = MemoryItem(
            conversation_id=conv_id,
            category=category,
            content=content.strip(),
            source_message_ids=source_message_ids or [],
            confidence=confidence,
            fact_type=fact_type,
        )
        saved = self.db.upsert_contact_memory(item)
        self.render_contact_markdown(conv_id)
        return saved

    def extract_from_messages(
        self,
        *,
        contact: str,
        messages: list[Message],
    ) -> MemoryExtractionReport:
        """Incrementally extract non-sensitive long-term memories with deduplication."""
        conv_id = self.db.resolve_conversation_id(contact) or contact
        existing_before = {(m.category, m.content) for m in self.db.list_contact_memories(conv_id)}
        candidates, skipped_sensitive = self.extractor.extract_candidates(
            conversation_id=conv_id,
            messages=messages,
        )
        saved_items: list[MemoryItem] = []
        new_count = 0
        dedup_count = 0
        for cand in candidates:
            key = (cand.category, cand.content)
            saved = self.db.upsert_contact_memory(cand)
            saved_items.append(saved)
            if key in existing_before:
                dedup_count += 1
            else:
                new_count += 1
                existing_before.add(key)

        if saved_items:
            self.render_contact_markdown(conv_id)

        return MemoryExtractionReport(
            contact=conv_id,
            scanned_messages=len(messages),
            extracted_count=new_count,
            deduplicated_count=dedup_count,
            skipped_sensitive_count=skipped_sensitive,
            items=saved_items,
        )

    def sync_from_markdown(self, contact: str) -> dict[str, int]:
        """Validate human edits in data/memory/<contact>.md and reconcile into SQLite.

        SQLite remains the Single Source of Truth; after reconciling, Markdown is re-rendered
        canonically so both views stay strictly consistent.
        """
        conv_id = self.db.resolve_conversation_id(contact) or contact
        md_path = self.memory_dir / f"{_safe_filename(conv_id)}.md"
        if not md_path.is_file():
            raise FileNotFoundError(f"Markdown memory view not found: {md_path}")

        current_category: str | None = None
        parsed_items: list[MemoryItem] = []
        skipped_invalid = 0

        for raw_line in md_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if line.startswith("## "):
                cat = line[3:].strip()
                current_category = cat if cat in _VALID_CATEGORIES else None
                continue
            if not current_category or not line.startswith("- "):
                continue
            match = _MD_LINE_RE.match(line)
            if not match:
                # Allow simple human-written bullet: `- some fact`
                plain = line[2:].strip()
                if not plain or self.extractor.contains_sensitive_pii(plain):
                    skipped_invalid += 1
                    continue
                parsed_items.append(
                    MemoryItem(
                        conversation_id=conv_id,
                        category=current_category,  # type: ignore[arg-type]
                        content=plain,
                        source_message_ids=[],
                        confidence=0.85,
                        fact_type="fact",
                    )
                )
                continue

            content = match.group("content").strip()
            if not content or self.extractor.contains_sensitive_pii(content):
                skipped_invalid += 1
                continue
            raw_src = (match.group("src") or "").strip()
            sources = (
                []
                if not raw_src or raw_src == "manual"
                else [s.strip() for s in raw_src.split(",") if s.strip()]
            )
            conf = min(1.0, max(0.0, float(match.group("conf"))))
            mid = (match.group("mid") or "").strip()
            item = MemoryItem(
                conversation_id=conv_id,
                category=current_category,  # type: ignore[arg-type]
                content=content,
                source_message_ids=sources,
                confidence=conf,
                fact_type=match.group("fact_type"),  # type: ignore[arg-type]
            )
            if mid:
                item.memory_id = mid
            parsed_items.append(item)

        existing = self.db.list_contact_memories(conv_id)
        desired_keys = {(i.category, i.content) for i in parsed_items}
        removed = 0
        for old in existing:
            if (old.category, old.content) not in desired_keys:
                self.db.delete_contact_memory(old.memory_id)
                removed += 1

        upserted = 0
        for item in parsed_items:
            self.db.upsert_contact_memory(item)
            upserted += 1

        self.render_contact_markdown(conv_id)
        return {
            "upserted": upserted,
            "removed": removed,
            "skipped_invalid": skipped_invalid,
        }

    def delete_memory(self, contact: str, memory_id: str) -> bool:
        deleted = self.db.delete_contact_memory(memory_id)
        conv_id = self.db.resolve_conversation_id(contact)
        if deleted and conv_id:
            self.render_contact_markdown(conv_id)
        return deleted

    def render_contact_markdown(self, conversation_id: str) -> Path:
        """Render SQLite contact memories to a readable Markdown view."""
        profile = self.db.get_contact_profile(conversation_id)
        display_name = profile.display_name if profile else conversation_id
        memories = self.db.list_contact_memories(conversation_id)

        grouped: dict[str, list[MemoryItem]] = defaultdict(list)
        for m in memories:
            grouped[m.category].append(m)

        lines = [
            f"# 联系人长期记忆：{display_name}",
            "",
            f"- Conversation ID: `{conversation_id}`",
            "- 权威数据源：SQLite (`contact_memories`)；此文件为同步渲染视图。",
            "- 如人工编辑此文件，请运行 `socialmind memory sync --contact <name>` 校验写回 SQLite。",
            "",
        ]
        if not memories:
            lines.append("_暂无记录的长期记忆。_")
        else:
            for cat, items in sorted(grouped.items()):
                lines.append(f"## {cat}")
                for item in items:
                    sources = (
                        ", ".join(item.source_message_ids) if item.source_message_ids else "manual"
                    )
                    lines.append(
                        f"- [{item.fact_type} | conf={item.confidence:.2f} | id={item.memory_id}] "
                        f"{item.content} _(src: {sources})_"
                    )
                lines.append("")

        out_path = self.memory_dir / f"{_safe_filename(conversation_id)}.md"
        out_path.write_text("\n".join(lines), encoding="utf-8")
        return out_path

    def remove_contact_markdown(self, conversation_id: str) -> None:
        out_path = self.memory_dir / f"{_safe_filename(conversation_id)}.md"
        if out_path.exists():
            out_path.unlink()

    def set_user_preference(self, key: str, value: str) -> None:
        self.db.set_user_memory(key, value)
        self._render_user_markdown()

    def get_user_preferences(self) -> dict[str, str]:
        return self.db.get_user_memories()

    def _render_user_markdown(self) -> Path:
        prefs = self.db.get_user_memories()
        lines = [
            "# 用户表达习惯与偏好 (User Memory)",
            "",
            "- 权威数据源：SQLite (`user_memory`)；此文件为同步渲染视图。",
            "",
        ]
        for k, v in sorted(prefs.items()):
            lines.append(f"- **{k}**: {v}")
        out_path = self.memory_dir / "user_profile.md"
        out_path.write_text("\n".join(lines), encoding="utf-8")
        return out_path
