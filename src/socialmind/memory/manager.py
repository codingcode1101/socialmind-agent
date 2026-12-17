"""Hybrid Memory Manager: SQLite as Single Source of Truth + Markdown human-readable views."""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from socialmind.schemas.memory import FactType, MemoryCategory, MemoryItem
from socialmind.storage.database import Database


def _safe_filename(identifier: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\u4e00-\u9fff-]+", "_", identifier).strip("_") or "contact"


class MemoryManager:
    """Manages Contact Memory, User Memory, and Episodic Memory with Markdown view sync."""

    def __init__(self, db: Database, memory_dir: Path) -> None:
        self.db = db
        self.memory_dir = Path(memory_dir)
        self.memory_dir.mkdir(parents=True, exist_ok=True)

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
    ) -> MemoryItem:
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
