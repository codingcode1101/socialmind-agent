"""SQLite + FTS5 local storage layer (Single Source of Truth)."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    delete,
    func,
    select,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from socialmind.schemas.memory import MemoryItem
from socialmind.schemas.message import (
    ContactProfile,
    ConversationStatistics,
    ImportReport,
    Message,
    normalize_timestamp,
)


class Base(DeclarativeBase):
    pass


class ContactORM(Base):
    __tablename__ = "contacts"

    conversation_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(255), index=True)
    platform: Mapped[str] = mapped_column(String(64), default="generic")
    is_group: Mapped[bool] = mapped_column(Boolean, default=False)
    aliases_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )


class MessageORM(Base):
    __tablename__ = "messages"

    message_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    platform: Mapped[str] = mapped_column(String(64), default="generic")
    conversation_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("contacts.conversation_id", ondelete="CASCADE"),
        index=True,
    )
    sender_id: Mapped[str] = mapped_column(String(255), index=True)
    sender_name: Mapped[str] = mapped_column(String(255))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    message_type: Mapped[str] = mapped_column(String(64), default="text")
    content: Mapped[str] = mapped_column(Text, default="")
    reply_to: Mapped[str | None] = mapped_column(String(255), nullable=True)
    attachment_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")


class ContactMemoryORM(Base):
    __tablename__ = "contact_memories"

    memory_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("contacts.conversation_id", ondelete="CASCADE"),
        index=True,
    )
    category: Mapped[str] = mapped_column(String(64), index=True)
    content: Mapped[str] = mapped_column(Text)
    source_message_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    confidence: Mapped[float] = mapped_column(Float, default=0.8)
    fact_type: Mapped[str] = mapped_column(String(32), default="fact")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )


class UserMemoryORM(Base):
    __tablename__ = "user_memory"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )


class ImportLogORM(Base):
    __tablename__ = "import_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_path: Mapped[str] = mapped_column(Text)
    file_format: Mapped[str] = mapped_column(String(32))
    total_records: Mapped[int] = mapped_column(Integer)
    imported_count: Mapped[int] = mapped_column(Integer)
    duplicate_count: Mapped[int] = mapped_column(Integer)
    error_count: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )


def _orm_to_message(row: MessageORM, contact: ContactORM | None = None) -> Message:
    return Message(
        message_id=row.message_id,
        platform=row.platform,
        conversation_id=row.conversation_id,
        conversation_name=contact.display_name if contact else None,
        is_group=contact.is_group if contact else False,
        sender_id=row.sender_id,
        sender_name=row.sender_name,
        timestamp=normalize_timestamp(row.timestamp),
        message_type=row.message_type,
        content=row.content,
        reply_to=row.reply_to,
        attachment_path=row.attachment_path,
        metadata=json.loads(row.metadata_json or "{}"),
    )


def _orm_to_memory(row: ContactMemoryORM) -> MemoryItem:
    return MemoryItem(
        memory_id=row.memory_id,
        conversation_id=row.conversation_id,
        category=row.category,  # type: ignore[arg-type]
        content=row.content,
        source_message_ids=json.loads(row.source_message_ids_json or "[]"),
        confidence=row.confidence,
        fact_type=row.fact_type,  # type: ignore[arg-type]
        created_at=normalize_timestamp(row.created_at),
        updated_at=normalize_timestamp(row.updated_at),
    )


class Database:
    """Manages SQLite tables and FTS5 full-text search index."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        if str(db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            url = f"sqlite:///{self.db_path.resolve().as_posix()}"
        else:
            url = "sqlite:///:memory:"
        self.engine = create_engine(url, future=True)
        self.session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)
        self._init_schema()

    def _init_schema(self) -> None:
        Base.metadata.create_all(self.engine)
        with self.engine.begin() as conn:
            conn.execute(text("PRAGMA foreign_keys = ON;"))
            conn.execute(
                text(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
                        message_id UNINDEXED,
                        conversation_id UNINDEXED,
                        sender_name,
                        content,
                        tokenize='unicode61'
                    );
                    """
                )
            )

    def session(self) -> Session:
        return self.session_factory()

    def close(self) -> None:
        """Dispose SQLAlchemy connection pool (important on Windows before deleting DB files)."""
        self.engine.dispose()

    def resolve_conversation_id(self, identifier: str) -> str | None:
        """Resolve a contact by exact conversation_id or display_name (case-insensitive)."""
        cleaned = identifier.strip()
        with self.session() as sess:
            exact = sess.get(ContactORM, cleaned)
            if exact:
                return exact.conversation_id
            stmt = select(ContactORM).where(func.lower(ContactORM.display_name) == cleaned.lower())
            found = sess.execute(stmt).scalar_one_or_none()
            if found:
                return found.conversation_id
            # Substring fallback for convenience
            all_contacts = sess.execute(select(ContactORM)).scalars().all()
            for c in all_contacts:
                if cleaned.lower() in c.display_name.lower():
                    return c.conversation_id
        return None

    def upsert_messages(self, messages: list[Message]) -> tuple[int, int, list[str]]:
        """Insert messages with deduplication and sync FTS5 index.

        Returns: (imported_count, duplicate_count, affected_conversation_ids)
        """
        imported = 0
        duplicates = 0
        affected: set[str] = set()
        now = datetime.now(UTC)

        with self.session() as sess:
            existing_contacts: dict[str, ContactORM] = {
                c.conversation_id: c for c in sess.execute(select(ContactORM)).scalars().all()
            }
            incoming_ids = [m.ensure_id().message_id for m in messages]
            existing_ids: set[str] = set()
            if incoming_ids:
                # Chunk query for SQLite variable limits
                for i in range(0, len(incoming_ids), 500):
                    chunk = incoming_ids[i : i + 500]
                    rows = sess.execute(
                        select(MessageORM.message_id).where(MessageORM.message_id.in_(chunk))
                    ).scalars()
                    existing_ids.update(rows)

            seen_in_batch: set[str] = set()
            for msg in messages:
                msg.ensure_id()
                if msg.message_id in existing_ids or msg.message_id in seen_in_batch:
                    duplicates += 1
                    continue
                seen_in_batch.add(msg.message_id)

                if msg.conversation_id not in existing_contacts:
                    display_name = msg.conversation_name or msg.conversation_id
                    contact = ContactORM(
                        conversation_id=msg.conversation_id,
                        display_name=display_name,
                        platform=msg.platform,
                        is_group=msg.is_group,
                        created_at=now,
                        updated_at=now,
                    )
                    sess.add(contact)
                    sess.flush()
                    existing_contacts[msg.conversation_id] = contact
                else:
                    contact = existing_contacts[msg.conversation_id]
                    if msg.conversation_name and contact.display_name == contact.conversation_id:
                        contact.display_name = msg.conversation_name
                    if msg.is_group and not contact.is_group:
                        contact.is_group = True
                    contact.updated_at = now

                orm_msg = MessageORM(
                    message_id=msg.message_id,
                    platform=msg.platform,
                    conversation_id=msg.conversation_id,
                    sender_id=msg.sender_id,
                    sender_name=msg.sender_name,
                    timestamp=msg.timestamp,
                    message_type=msg.message_type,
                    content=msg.content,
                    reply_to=msg.reply_to,
                    attachment_path=msg.attachment_path,
                    metadata_json=json.dumps(msg.metadata, ensure_ascii=False),
                )
                sess.add(orm_msg)
                sess.execute(
                    text(
                        """
                        INSERT INTO messages_fts (message_id, conversation_id, sender_name, content)
                        VALUES (:message_id, :conversation_id, :sender_name, :content)
                        """
                    ),
                    {
                        "message_id": msg.message_id,
                        "conversation_id": msg.conversation_id,
                        "sender_name": msg.sender_name,
                        "content": msg.content,
                    },
                )
                imported += 1
                affected.add(msg.conversation_id)

            sess.commit()
        return imported, duplicates, sorted(affected)

    def record_import_log(self, report: ImportReport) -> None:
        with self.session() as sess:
            sess.add(
                ImportLogORM(
                    source_path=report.source_path,
                    file_format=report.file_format,
                    total_records=report.total_records,
                    imported_count=report.imported_count,
                    duplicate_count=report.duplicate_count,
                    error_count=report.error_count,
                )
            )
            sess.commit()

    def list_contacts(self, is_group: bool | None = None) -> list[ContactProfile]:
        with self.session() as sess:
            stmt = select(ContactORM)
            if is_group is not None:
                stmt = stmt.where(ContactORM.is_group == is_group)
            contacts = sess.execute(stmt.order_by(ContactORM.display_name)).scalars().all()
            profiles: list[ContactProfile] = []
            for c in contacts:
                agg = sess.execute(
                    select(
                        func.count(MessageORM.message_id),
                        func.min(MessageORM.timestamp),
                        func.max(MessageORM.timestamp),
                    ).where(MessageORM.conversation_id == c.conversation_id)
                ).one()
                profiles.append(
                    ContactProfile(
                        conversation_id=c.conversation_id,
                        display_name=c.display_name,
                        platform=c.platform,
                        is_group=c.is_group,
                        message_count=int(agg[0] or 0),
                        first_message_at=normalize_timestamp(agg[1]) if agg[1] else None,
                        last_message_at=normalize_timestamp(agg[2]) if agg[2] else None,
                        aliases=json.loads(c.aliases_json or "[]"),
                    )
                )
            return profiles

    def get_contact_profile(self, identifier: str) -> ContactProfile | None:
        conv_id = self.resolve_conversation_id(identifier)
        if not conv_id:
            return None
        for p in self.list_contacts():
            if p.conversation_id == conv_id:
                return p
        return None

    def search_messages(
        self,
        *,
        contact: str | None = None,
        query: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        is_group: bool | None = None,
        limit: int = 50,
    ) -> list[Message]:
        """Search messages using SQLite FTS5 with CJK substring fallback and structured filters."""
        conv_id: str | None = None
        if contact:
            conv_id = self.resolve_conversation_id(contact)
            if conv_id is None:
                return []

        with self.session() as sess:
            contact_map = {
                c.conversation_id: c for c in sess.execute(select(ContactORM)).scalars().all()
            }
            candidate_ids: set[str] | None = None
            if query and query.strip():
                q_clean = query.strip()
                candidate_ids = set()
                # 1. FTS5 MATCH (sanitize special operators)
                fts_tokens = re.findall(r"[\w\u4e00-\u9fff]+", q_clean)
                if fts_tokens:
                    fts_expr = " AND ".join(f'"{t}"' for t in fts_tokens)
                    try:
                        fts_rows = sess.execute(
                            text("SELECT message_id FROM messages_fts WHERE messages_fts MATCH :q"),
                            {"q": fts_expr},
                        ).scalars()
                        candidate_ids.update(fts_rows)
                    except Exception:
                        pass
                # 2. Substring LIKE fallback (essential for CJK substrings in unicode61 FTS5)
                like_stmt = select(MessageORM.message_id).where(
                    MessageORM.content.ilike(f"%{q_clean}%")
                )
                if conv_id:
                    like_stmt = like_stmt.where(MessageORM.conversation_id == conv_id)
                candidate_ids.update(sess.execute(like_stmt).scalars().all())
                if not candidate_ids:
                    return []

            stmt = select(MessageORM)
            if conv_id:
                stmt = stmt.where(MessageORM.conversation_id == conv_id)
            if is_group is not None:
                group_ids = [cid for cid, c in contact_map.items() if c.is_group == is_group]
                if not group_ids:
                    return []
                stmt = stmt.where(MessageORM.conversation_id.in_(group_ids))
            if start_time:
                stmt = stmt.where(MessageORM.timestamp >= normalize_timestamp(start_time))
            if end_time:
                stmt = stmt.where(MessageORM.timestamp <= normalize_timestamp(end_time))
            if candidate_ids is not None:
                stmt = stmt.where(MessageORM.message_id.in_(list(candidate_ids)))

            stmt = stmt.order_by(MessageORM.timestamp.desc()).limit(limit)
            rows = sess.execute(stmt).scalars().all()
            return [_orm_to_message(r, contact_map.get(r.conversation_id)) for r in reversed(rows)]

    def get_recent_messages(self, contact: str, limit: int = 20) -> list[Message]:
        return self.search_messages(contact=contact, limit=limit)

    def get_message_context(
        self,
        message_id: str,
        before: int = 5,
        after: int = 5,
    ) -> list[Message]:
        """Return messages surrounding a target message_id within the same conversation."""
        with self.session() as sess:
            target = sess.get(MessageORM, message_id)
            if not target:
                return []
            contact = sess.get(ContactORM, target.conversation_id)
            all_rows = (
                sess.execute(
                    select(MessageORM)
                    .where(MessageORM.conversation_id == target.conversation_id)
                    .order_by(MessageORM.timestamp.asc(), MessageORM.message_id.asc())
                )
                .scalars()
                .all()
            )
            idx = next((i for i, r in enumerate(all_rows) if r.message_id == message_id), None)
            if idx is None:
                return []
            start = max(0, idx - before)
            end = min(len(all_rows), idx + after + 1)
            return [_orm_to_message(r, contact) for r in all_rows[start:end]]

    def compute_statistics(
        self,
        contact: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> ConversationStatistics | None:
        conv_id = self.resolve_conversation_id(contact)
        if not conv_id:
            return None
        profile = self.get_contact_profile(conv_id)
        if not profile:
            return None

        messages = self.search_messages(
            contact=conv_id,
            start_time=start_time,
            end_time=end_time,
            limit=10000,
        )
        if not messages:
            return ConversationStatistics(
                conversation_id=conv_id,
                display_name=profile.display_name,
                is_group=profile.is_group,
                total_messages=0,
            )

        msg_counts: Counter[str] = Counter()
        char_totals: defaultdict[str, int] = defaultdict(int)
        initiated: Counter[str] = Counter()
        reply_delays: defaultdict[str, list[float]] = defaultdict(list)
        daily_counts: Counter[str] = Counter()
        word_counts: Counter[str] = Counter()

        prev_msg: Message | None = None
        session_gap_seconds = 4 * 3600  # 4 hours defines a new conversation session

        for idx, msg in enumerate(messages):
            sender = msg.sender_name
            msg_counts[sender] += 1
            char_totals[sender] += len(msg.content)
            daily_counts[msg.timestamp.strftime("%Y-%m-%d")] += 1

            # Simple keyword extraction (ASCII words >=3 chars or Chinese phrases >=2 chars)
            for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}|[\u4e00-\u9fff]{2,4}", msg.content):
                if token not in {
                    "我们",
                    "你们",
                    "今天",
                    "明天",
                    "可以",
                    "好的",
                    "这个",
                    "那个",
                    "一下",
                    "什么",
                }:
                    word_counts[token.lower()] += 1

            if idx == 0:
                initiated[sender] += 1
            elif prev_msg is not None:
                delta = (msg.timestamp - prev_msg.timestamp).total_seconds()
                if delta >= session_gap_seconds:
                    initiated[sender] += 1
                elif prev_msg.sender_id != msg.sender_id and 0 <= delta < session_gap_seconds:
                    reply_delays[sender].append(delta)
            prev_msg = msg

        avg_len = {s: round(char_totals[s] / cnt, 1) for s, cnt in msg_counts.items() if cnt > 0}
        med_reply = {s: round(float(median(vals)), 1) for s, vals in reply_delays.items() if vals}

        return ConversationStatistics(
            conversation_id=conv_id,
            display_name=profile.display_name,
            is_group=profile.is_group,
            total_messages=len(messages),
            date_range_start=messages[0].timestamp,
            date_range_end=messages[-1].timestamp,
            messages_by_sender=dict(msg_counts),
            avg_length_by_sender=avg_len,
            initiated_sessions_by_sender=dict(initiated),
            median_reply_seconds_by_sender=med_reply,
            daily_message_counts=dict(sorted(daily_counts.items())),
            top_keywords=[k for k, _ in word_counts.most_common(8)],
        )

    # --- Contact & User Memory CRUD ---

    def list_contact_memories(self, contact: str) -> list[MemoryItem]:
        conv_id = self.resolve_conversation_id(contact)
        if not conv_id:
            return []
        with self.session() as sess:
            rows = (
                sess.execute(
                    select(ContactMemoryORM)
                    .where(ContactMemoryORM.conversation_id == conv_id)
                    .order_by(ContactMemoryORM.category, ContactMemoryORM.updated_at.desc())
                )
                .scalars()
                .all()
            )
            return [_orm_to_memory(r) for r in rows]

    def upsert_contact_memory(self, item: MemoryItem) -> MemoryItem:
        """Insert or deduplicate-update a contact memory entry."""
        now = datetime.now(UTC)
        with self.session() as sess:
            # Ensure contact exists
            if not sess.get(ContactORM, item.conversation_id):
                sess.add(
                    ContactORM(
                        conversation_id=item.conversation_id,
                        display_name=item.conversation_id,
                        platform="generic",
                        is_group=False,
                    )
                )
                sess.flush()

            existing = sess.execute(
                select(ContactMemoryORM).where(
                    ContactMemoryORM.conversation_id == item.conversation_id,
                    ContactMemoryORM.category == item.category,
                    ContactMemoryORM.content == item.content,
                )
            ).scalar_one_or_none()

            if existing:
                merged_sources = sorted(
                    set(json.loads(existing.source_message_ids_json or "[]"))
                    | set(item.source_message_ids)
                )
                existing.source_message_ids_json = json.dumps(merged_sources, ensure_ascii=False)
                existing.confidence = max(existing.confidence, item.confidence)
                existing.fact_type = item.fact_type
                existing.updated_at = now
                sess.commit()
                return _orm_to_memory(existing)

            orm = ContactMemoryORM(
                memory_id=item.memory_id,
                conversation_id=item.conversation_id,
                category=item.category,
                content=item.content,
                source_message_ids_json=json.dumps(item.source_message_ids, ensure_ascii=False),
                confidence=item.confidence,
                fact_type=item.fact_type,
                created_at=item.created_at,
                updated_at=now,
            )
            sess.add(orm)
            sess.commit()
            return _orm_to_memory(orm)

    def delete_contact_memory(self, memory_id: str) -> bool:
        with self.session() as sess:
            obj = sess.get(ContactMemoryORM, memory_id)
            if not obj:
                return False
            sess.delete(obj)
            sess.commit()
            return True

    def set_user_memory(self, key: str, value: str) -> None:
        now = datetime.now(UTC)
        with self.session() as sess:
            existing = sess.get(UserMemoryORM, key)
            if existing:
                existing.value = value
                existing.updated_at = now
            else:
                sess.add(UserMemoryORM(key=key, value=value, updated_at=now))
            sess.commit()

    def get_user_memories(self) -> dict[str, str]:
        with self.session() as sess:
            rows = sess.execute(select(UserMemoryORM)).scalars().all()
            return {r.key: r.value for r in rows}

    def delete_contact_cascade(self, contact: str) -> dict[str, Any]:
        """Atomically delete a contact, all its messages, FTS5 rows, and derived memories."""
        conv_id = self.resolve_conversation_id(contact)
        if not conv_id:
            return {"deleted": False, "conversation_id": None}

        with self.session() as sess:
            msg_count = int(
                sess.execute(
                    select(func.count(MessageORM.message_id)).where(
                        MessageORM.conversation_id == conv_id
                    )
                ).scalar_one()
                or 0
            )
            mem_count = int(
                sess.execute(
                    select(func.count(ContactMemoryORM.memory_id)).where(
                        ContactMemoryORM.conversation_id == conv_id
                    )
                ).scalar_one()
                or 0
            )
            sess.execute(
                text("DELETE FROM messages_fts WHERE conversation_id = :cid"),
                {"cid": conv_id},
            )
            sess.execute(
                delete(ContactMemoryORM).where(ContactMemoryORM.conversation_id == conv_id)
            )
            sess.execute(delete(MessageORM).where(MessageORM.conversation_id == conv_id))
            sess.execute(delete(ContactORM).where(ContactORM.conversation_id == conv_id))
            sess.commit()

        return {
            "deleted": True,
            "conversation_id": conv_id,
            "deleted_messages": msg_count,
            "deleted_memories": mem_count,
        }
