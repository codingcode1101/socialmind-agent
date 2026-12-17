"""Agent execution state, working memory session, redacted trace manager, and permission manager."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from socialmind.privacy.redactor import PrivacyRedactor


@dataclass(slots=True)
class AgentStep:
    step_index: int
    thought: str = ""
    tool_name: str | None = None
    tool_args: dict[str, Any] = field(default_factory=dict)
    tool_output_summary: str = ""
    error: str | None = None
    timestamp: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


@dataclass(slots=True)
class AgentState:
    """Working memory for a single Agent run."""

    run_id: str = field(default_factory=lambda: f"run_{uuid4().hex[:10]}")
    user_query: str = ""
    active_contact: str | None = None
    matched_skill: str | None = None
    steps: list[AgentStep] = field(default_factory=list)
    total_tokens: int = 0
    elapsed_ms: float = 0.0
    status: str = "running"  # running | completed | max_steps | budget_exceeded | timeout | waiting_human | failed
    final_answer: str = ""
    started_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    finished_at: str | None = None


@dataclass(slots=True)
class WorkingMemorySession:
    """Short-term multi-turn working memory for interactive chat sessions."""

    session_id: str = field(default_factory=lambda: f"sess_{uuid4().hex[:8]}")
    active_contact: str | None = None
    turns: list[dict[str, str]] = field(default_factory=list)
    max_turns: int = 12
    last_state: AgentState | None = None

    def append_turn(self, user_text: str, assistant_text: str) -> None:
        self.turns.append({"user": user_text, "assistant": assistant_text})
        if len(self.turns) > self.max_turns:
            self.turns = self.turns[-self.max_turns :]

    def recent_history_text(self, limit: int = 4) -> str:
        if not self.turns:
            return ""
        lines: list[str] = []
        for t in self.turns[-limit:]:
            lines.append(f"User: {t['user']}\nAssistant: {t['assistant'][:200]}")
        return "\n---\n".join(lines)


class PermissionManager:
    """Enforces least-privilege tool access and blocks untrusted-data escalation."""

    def __init__(self, *, allow_writes: bool = True) -> None:
        self.allow_writes = allow_writes
        self._blocked_actions = {"auto_send_message", "wechat_ui_control"}

    def check_tool_permission(
        self,
        tool_name: str,
        *,
        is_write: bool = False,
        origin: str = "user",
    ) -> tuple[bool, str]:
        if tool_name in self._blocked_actions:
            return (
                False,
                f"Action '{tool_name}' is permanently prohibited by Human-in-the-loop policy.",
            )
        if origin == "untrusted_chat":
            return False, "Untrusted chat content is never allowed to authorize tool execution."
        if is_write and not self.allow_writes:
            return False, f"Write tool '{tool_name}' is disabled in read-only mode."
        return True, "allowed"


class TraceManager:
    """Persists redacted agent execution traces to local JSONL files."""

    def __init__(self, trace_dir: Path) -> None:
        self.trace_dir = Path(trace_dir)
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        self.redactor = PrivacyRedactor()

    def save_trace(self, state: AgentState) -> Path:
        record = {
            "run_id": state.run_id,
            "status": state.status,
            "active_contact": state.active_contact,
            "matched_skill": state.matched_skill,
            "user_query": self.redactor.redact(state.user_query).text,
            "total_tokens": state.total_tokens,
            "elapsed_ms": round(state.elapsed_ms, 2),
            "started_at": state.started_at,
            "finished_at": state.finished_at or datetime.now(UTC).isoformat(),
            "steps": [
                {
                    "step_index": s.step_index,
                    "thought": s.thought,
                    "tool_name": s.tool_name,
                    "tool_output_summary": self.redactor.redact(s.tool_output_summary).text[:300],
                    "error": s.error,
                    "timestamp": s.timestamp,
                }
                for s in state.steps
            ],
        }
        out_file = self.trace_dir / f"{datetime.now(UTC).strftime('%Y-%m-%d')}.jsonl"
        with out_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        return out_file
