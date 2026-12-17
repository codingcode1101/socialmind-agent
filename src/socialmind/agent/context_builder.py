"""Dynamic, token-budgeted Context Builder with untrusted data isolation."""

from __future__ import annotations

from socialmind.privacy.redactor import PromptInjectionGuard
from socialmind.schemas.memory import MemoryItem
from socialmind.schemas.message import ConversationStatistics, Message


def estimate_tokens(text: str) -> int:
    """Conservative token estimator covering mixed CJK and ASCII text."""
    return max(1, int(len(text) / 2.2))


class ContextBuilder:
    """Constructs compact, relevant, and injection-isolated context within a token budget."""

    def __init__(self, max_tokens: int = 4000) -> None:
        self.max_tokens = max_tokens
        self.guard = PromptInjectionGuard()

    def _format_messages(self, messages: list[Message], token_budget: int) -> str:
        lines: list[str] = []
        used = 0
        # Prefer the most recent messages if budget is tight
        for msg in reversed(messages):
            injection_hits = self.guard.detect(msg.content)
            flag = " [SUSPICIOUS_INJECTION_DETECTED]" if injection_hits else ""
            line = (
                f"[{msg.message_id} | {msg.timestamp.isoformat()}] "
                f"{msg.sender_name}: {msg.content}{flag}"
            )
            cost = estimate_tokens(line)
            if used + cost > token_budget and lines:
                break
            lines.append(line)
            used += cost
        lines.reverse()
        return "\n".join(lines) if lines else "(无匹配聊天记录)"

    def build_analysis_context(
        self,
        *,
        contact: str,
        messages: list[Message],
        memories: list[MemoryItem],
        stats: ConversationStatistics | None,
    ) -> str:
        sections: list[str] = []
        if stats:
            sections.append(
                "### 客观统计摘要\n"
                f"- 会话对象：{stats.display_name}（总消息 {stats.total_messages} 条）\n"
                f"- 各方消息数：{stats.messages_by_sender}\n"
                f"- 主动开启话题次数：{stats.initiated_sessions_by_sender}\n"
                f"- 回复时间中位数（秒）：{stats.median_reply_seconds_by_sender}\n"
                f"- 高频关键词：{', '.join(stats.top_keywords) or '无'}"
            )
        if memories:
            mem_lines = [
                f"- [{m.category} | {m.fact_type} | conf={m.confidence:.2f}] {m.content}"
                for m in memories[:15]
            ]
            sections.append("### 联系人长期记忆\n" + "\n".join(mem_lines))

        header_tokens = estimate_tokens("\n\n".join(sections))
        msg_budget = max(500, self.max_tokens - header_tokens - 300)
        formatted_msgs = self._format_messages(messages, token_budget=msg_budget)
        sections.append(
            "### 聊天记录证据\n"
            + self.guard.wrap_untrusted_block(formatted_msgs, label=f"chat:{contact}")
        )
        return "\n\n".join(sections)

    def build_reply_context(
        self,
        *,
        contact: str,
        recent_messages: list[Message],
        related_messages: list[Message],
        memories: list[MemoryItem],
        user_preferences: dict[str, str],
    ) -> str:
        sections: list[str] = []
        if user_preferences:
            pref_lines = [f"- {k}: {v}" for k, v in sorted(user_preferences.items())]
            sections.append("### 用户表达习惯\n" + "\n".join(pref_lines))
        if memories:
            mem_lines = [f"- [{m.category}] {m.content}" for m in memories[:10]]
            sections.append("### 联系人记忆\n" + "\n".join(mem_lines))

        # Deduplicate recent + related messages preserving chronological order
        seen: set[str] = set()
        merged: list[Message] = []
        for m in sorted(recent_messages + related_messages, key=lambda x: x.timestamp):
            if m.message_id not in seen:
                seen.add(m.message_id)
                merged.append(m)

        used = estimate_tokens("\n\n".join(sections))
        msg_budget = max(500, self.max_tokens - used - 400)
        formatted_msgs = self._format_messages(merged, token_budget=msg_budget)
        sections.append(
            "### 最近与历史相关聊天上下文\n"
            + self.guard.wrap_untrusted_block(formatted_msgs, label=f"reply_ctx:{contact}")
        )
        return "\n\n".join(sections)
