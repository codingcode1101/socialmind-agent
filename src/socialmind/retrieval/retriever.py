"""Retrieval interface (SQLite + FTS5 in Phase 1; extensible to vector/hybrid later)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, datetime, timedelta

from socialmind.schemas.message import ContactProfile, ConversationStatistics, Message
from socialmind.storage.database import Database


class BaseRetriever(ABC):
    """Abstract retriever enabling future vector or hybrid search backends."""

    @abstractmethod
    def search(
        self,
        *,
        contact: str | None = None,
        query: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        is_group: bool | None = None,
        limit: int = 50,
    ) -> list[Message]:
        """Search messages with optional filters."""


class SQLiteFTSRetriever(BaseRetriever):
    """Phase 1 retriever backed by SQLite + FTS5."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def search(
        self,
        *,
        contact: str | None = None,
        query: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        is_group: bool | None = None,
        limit: int = 50,
    ) -> list[Message]:
        return self.db.search_messages(
            contact=contact,
            query=query,
            start_time=start_time,
            end_time=end_time,
            is_group=is_group,
            limit=limit,
        )

    def get_recent(self, contact: str, limit: int = 20) -> list[Message]:
        return self.db.get_recent_messages(contact=contact, limit=limit)

    def get_recent_days(self, contact: str, days: int = 30, limit: int = 200) -> list[Message]:
        since = datetime.now(UTC) - timedelta(days=days)
        messages = self.db.search_messages(contact=contact, start_time=since, limit=limit)
        if not messages:
            # If synthetic/archived chats are older than N days from wall clock, fall back relative to latest msg
            profile = self.db.get_contact_profile(contact)
            if profile and profile.last_message_at:
                rel_since = profile.last_message_at - timedelta(days=days)
                messages = self.db.search_messages(
                    contact=contact, start_time=rel_since, limit=limit
                )
        return messages

    def get_context(self, message_id: str, before: int = 5, after: int = 5) -> list[Message]:
        return self.db.get_message_context(message_id=message_id, before=before, after=after)

    def list_contacts(self, is_group: bool | None = None) -> list[ContactProfile]:
        return self.db.list_contacts(is_group=is_group)

    def get_statistics(
        self,
        contact: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> ConversationStatistics | None:
        return self.db.compute_statistics(contact=contact, start_time=start_time, end_time=end_time)
