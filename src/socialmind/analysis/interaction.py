"""Objective social interaction analytics (strictly non-psychological, data-grounded)."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from statistics import median
from typing import Literal

from pydantic import BaseModel, Field

from socialmind.schemas.message import Message

TrendLabel = Literal["上升", "平稳", "下降", "样本不足"]


class ReplyDelayDistribution(BaseModel):
    count: int = 0
    min_seconds: float = 0.0
    median_seconds: float = 0.0
    p90_seconds: float = 0.0
    max_seconds: float = 0.0


class LengthDistribution(BaseModel):
    avg_chars: float = 0.0
    median_chars: float = 0.0
    max_chars: int = 0


class InteractionReport(BaseModel):
    """Comprehensive objective interaction analysis report."""

    contact: str
    total_messages: int = 0
    active_days: int = 0
    date_range: tuple[str, str] | None = None
    messages_by_sender: dict[str, int] = Field(default_factory=dict)
    message_share_by_sender: dict[str, float] = Field(default_factory=dict)
    initiated_sessions_by_sender: dict[str, int] = Field(default_factory=dict)
    reply_delays: dict[str, ReplyDelayDistribution] = Field(default_factory=dict)
    length_distributions: dict[str, LengthDistribution] = Field(default_factory=dict)
    daily_counts: dict[str, int] = Field(default_factory=dict)
    frequency_trend: TrendLabel = "样本不足"
    topic_counts: dict[str, int] = Field(default_factory=dict)
    disclaimer: str = (
        "以上所有指标均基于客观聊天记录统计，仅反映互动频率与形式特征，"
        "不得直接等同于对方的好感程度、情绪或心理状态。"
    )

    def render_ascii_chart(self, max_width: int = 24) -> str:
        """Render a compact ASCII bar chart of daily message counts."""
        if not self.daily_counts:
            return "(无按日统计数据)"
        peak = max(self.daily_counts.values()) or 1
        lines: list[str] = []
        for day, cnt in sorted(self.daily_counts.items())[-14:]:
            bar_len = max(1, int(round((cnt / peak) * max_width)))
            lines.append(f"{day} | {'#' * bar_len} ({cnt})")
        return "\n".join(lines)

    def render_markdown(self) -> str:
        """Export the interaction report as clean Markdown."""
        lines = [
            f"# 社交互动分析报告：{self.contact}",
            "",
            f"- 总消息数：{self.total_messages}",
            f"- 活跃天数：{self.active_days}",
            f"- 聊天频率趋势：{self.frequency_trend}",
            f"- 各方消息占比：{self.message_share_by_sender}",
            f"- 主动开启会话次数：{self.initiated_sessions_by_sender}",
            "",
            "## 回复时间分布（秒）",
        ]
        for sender, dist in self.reply_delays.items():
            lines.append(
                f"- **{sender}**：样本 {dist.count} 次，中位数 {dist.median_seconds}s，"
                f"P90 {dist.p90_seconds}s，范围 [{dist.min_seconds}s, {dist.max_seconds}s]"
            )
        lines.extend(["", "## 消息长度分布（字符）"])
        for sender, ldist in self.length_distributions.items():
            lines.append(
                f"- **{sender}**：平均 {ldist.avg_chars} 字，中位数 {ldist.median_chars} 字，最长 {ldist.max_chars} 字"
            )
        lines.extend(
            [
                "",
                "## 按日互动频率（近 14 个活跃日）",
                "```text",
                self.render_ascii_chart(),
                "```",
                "",
                f"> 说明：{self.disclaimer}",
            ]
        )
        return "\n".join(lines)


def _percentile(sorted_values: list[float], p: float) -> float:
    if not sorted_values:
        return 0.0
    idx = min(len(sorted_values) - 1, max(0, math.ceil(len(sorted_values) * p) - 1))
    return round(float(sorted_values[idx]), 1)


class InteractionAnalyzer:
    """Computes objective interaction metrics from ordered messages."""

    _STOPWORDS = {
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
        "没有",
        "还是",
        "就是",
    }

    def analyze(self, *, contact: str, messages: list[Message]) -> InteractionReport:
        if not messages:
            return InteractionReport(contact=contact)

        ordered = sorted(messages, key=lambda m: m.timestamp)
        counts: Counter[str] = Counter()
        lengths: defaultdict[str, list[int]] = defaultdict(list)
        initiated: Counter[str] = Counter()
        reply_delays: defaultdict[str, list[float]] = defaultdict(list)
        daily: Counter[str] = Counter()
        topics: Counter[str] = Counter()

        session_gap = 4 * 3600
        prev: Message | None = None

        for idx, msg in enumerate(ordered):
            sender = msg.sender_name
            counts[sender] += 1
            lengths[sender].append(len(msg.content))
            daily[msg.timestamp.strftime("%Y-%m-%d")] += 1

            for tok in re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}|[\u4e00-\u9fff]{2,4}", msg.content):
                low = tok.lower()
                if low not in self._STOPWORDS:
                    topics[low] += 1

            if idx == 0:
                initiated[sender] += 1
            elif prev is not None:
                delta = (msg.timestamp - prev.timestamp).total_seconds()
                if delta >= session_gap:
                    initiated[sender] += 1
                elif prev.sender_id != msg.sender_id and 0 <= delta < session_gap:
                    reply_delays[sender].append(delta)
            prev = msg

        total = len(ordered)
        shares = {s: round(c / total, 3) for s, c in counts.items()}

        delay_models: dict[str, ReplyDelayDistribution] = {}
        for sender, vals in reply_delays.items():
            svals = sorted(vals)
            delay_models[sender] = ReplyDelayDistribution(
                count=len(svals),
                min_seconds=round(svals[0], 1),
                median_seconds=round(float(median(svals)), 1),
                p90_seconds=_percentile(svals, 0.9),
                max_seconds=round(svals[-1], 1),
            )

        len_models: dict[str, LengthDistribution] = {}
        for sender, vals in lengths.items():
            len_models[sender] = LengthDistribution(
                avg_chars=round(sum(vals) / len(vals), 1),
                median_chars=round(float(median(vals)), 1),
                max_chars=max(vals),
            )

        sorted_days = sorted(daily.items())
        trend: TrendLabel = "样本不足"
        if len(sorted_days) >= 2:
            mid = len(sorted_days) // 2
            first_half = sum(v for _, v in sorted_days[:mid])
            second_half = sum(v for _, v in sorted_days[mid:])
            if second_half > first_half * 1.15:
                trend = "上升"
            elif second_half < first_half * 0.85:
                trend = "下降"
            else:
                trend = "平稳"

        return InteractionReport(
            contact=contact,
            total_messages=total,
            active_days=len(sorted_days),
            date_range=(
                ordered[0].timestamp.strftime("%Y-%m-%d"),
                ordered[-1].timestamp.strftime("%Y-%m-%d"),
            ),
            messages_by_sender=dict(counts),
            message_share_by_sender=shares,
            initiated_sessions_by_sender=dict(initiated),
            reply_delays=delay_models,
            length_distributions=len_models,
            daily_counts=dict(sorted_days),
            frequency_trend=trend,
            topic_counts=dict(topics.most_common(10)),
        )
