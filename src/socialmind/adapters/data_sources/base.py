"""Abstract base class for platform-specific chat data source adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from socialmind.schemas.message import Message


class DataSourceAdapter(ABC):
    """Normalizes raw platform records into SocialMind's unified Message schema."""

    platform: str = "generic"

    @abstractmethod
    def normalize_record(
        self,
        raw: dict[str, Any],
        *,
        default_conversation_id: str | None = None,
        default_conversation_name: str | None = None,
        default_is_group: bool = False,
    ) -> Message:
        """Convert one raw dictionary record into a normalized Message."""
