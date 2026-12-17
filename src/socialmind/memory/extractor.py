"""Incremental contact memory extraction with strict PII filtering and provenance."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from socialmind.privacy.redactor import PrivacyRedactor
from socialmind.schemas.memory import FactType, MemoryCategory, MemoryItem
from socialmind.schemas.message import Message


@dataclass(slots=True)
class MemoryExtractionReport:
    """Summary of an incremental memory extraction run."""

    contact: str
    scanned_messages: int = 0
    extracted_count: int = 0
    deduplicated_count: int = 0
    skipped_sensitive_count: int = 0
    items: list[MemoryItem] = field(default_factory=list)


class MemoryExtractor:
    """Extracts traceable, non-sensitive long-term memories from chat messages."""

    _RULES: tuple[tuple[MemoryCategory, FactType, float, re.Pattern[str], str], ...] = (
        (
            "interest",
            "fact",
            0.9,
            re.compile(r"(?:喜欢|爱喝|爱吃|经常去|想去|迷上|最近在看|在学)([^，。！？\n]{2,28})"),
            "兴趣/偏好",
        ),
        (
            "interest",
            "fact",
            0.85,
            re.compile(r"(手冲咖啡|羽毛球|爬山|露营|摄影|吉他|网球|读书|系统设计|Python|Agent)"),
            "提及兴趣/主题",
        ),
        (
            "commitment",
            "fact",
            0.9,
            re.compile(
                r"(?:我明天发|晚点发|我来订|答应|记得|待办[:：]?|周五前)([^，。！？\n]{2,35})"
            ),
            "历史约定/承诺",
        ),
        (
            "event",
            "fact",
            0.85,
            re.compile(r"((?:这周末|下周[一二三四五六日天]|周[五六日天]|明天)[^，。！？\n]{2,32})"),
            "计划/事件",
        ),
        (
            "communication_preference",
            "fact",
            0.85,
            re.compile(
                r"(?:平时|一般|比较喜欢|习惯)(?:直接|语音|文字|晚上|周末)([^，。！？\n]{0,24})"
            ),
            "沟通偏好",
        ),
    )

    _SENSITIVE_KEYWORDS = (
        "身份证",
        "银行卡",
        "卡号",
        "密码",
        "家庭住址",
        "门牌号",
        "病历",
        "体检报告",
        "微信号密码",
        "API Key",
    )

    def __init__(self) -> None:
        self.redactor = PrivacyRedactor()

    def contains_sensitive_pii(self, text: str) -> bool:
        """Return True if text contains sensitive PII that must NOT be stored in long-term memory."""
        if self.redactor.redact(text).redacted_counts:
            return True
        lowered = text.lower()
        return any(k.lower() in lowered for k in self._SENSITIVE_KEYWORDS)

    def extract_candidates(
        self,
        *,
        conversation_id: str,
        messages: list[Message],
    ) -> tuple[list[MemoryItem], int]:
        """Extract deduplicated candidate MemoryItems from messages.

        Returns: (candidates, skipped_sensitive_count)
        """
        candidates_by_key: dict[tuple[str, str], MemoryItem] = {}
        skipped_sensitive = 0

        for msg in messages:
            content = msg.content.strip()
            if not content:
                continue
            if self.contains_sensitive_pii(content):
                skipped_sensitive += 1
                continue

            for category, fact_type, confidence, pattern, label in self._RULES:
                match = pattern.search(content)
                if not match:
                    continue
                snippet = match.group(0).strip(" ，。！？：:")
                if len(snippet) < 3:
                    continue
                entry_text = f"{label}：{msg.sender_name} 提到「{snippet}」"
                key = (category, entry_text)
                if key in candidates_by_key:
                    existing = candidates_by_key[key]
                    if msg.message_id not in existing.source_message_ids:
                        existing.source_message_ids.append(msg.message_id)
                else:
                    candidates_by_key[key] = MemoryItem(
                        conversation_id=conversation_id,
                        category=category,
                        content=entry_text,
                        source_message_ids=[msg.message_id],
                        confidence=confidence,
                        fact_type=fact_type,
                    )

        return list(candidates_by_key.values()), skipped_sensitive
