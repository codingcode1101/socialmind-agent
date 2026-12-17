"""Schemas for chat analysis, AI reply generation, and group summaries."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ReplyStyle = Literal["自然", "幽默", "简洁", "真诚", "正式", "轻松", "高情商"]


class Citation(BaseModel):
    """Evidence citation pointing back to a concrete message."""

    message_id: str
    timestamp: str
    sender_name: str
    excerpt: str


class ChatAnalysisResult(BaseModel):
    """Structured analysis strictly separating facts, observations, inferences, and suggestions."""

    contact: str
    question: str
    facts: list[str] = Field(default_factory=list, description="聊天记录中的客观事实")
    observations: list[str] = Field(default_factory=list, description="基于数据的客观观察")
    uncertain_inferences: list[str] = Field(
        default_factory=list,
        description="存在不确定性的推测（非确定事实）",
    )
    suggestions: list[str] = Field(default_factory=list, description="可执行的沟通建议")
    citations: list[Citation] = Field(default_factory=list, description="关键结论对应的消息引用")
    disclaimer: str = Field(
        default="以上分析仅基于已导入的局部聊天记录；推测项不等同于对方的真实心理或态度。",
    )


class ReplyRequest(BaseModel):
    """Input payload for generating human-in-the-loop reply suggestions."""

    contact: str
    latest_message: str
    intent: str = Field(default="自然回应并推进对话")
    style: ReplyStyle = Field(default="自然")
    extra_instructions: str | None = None


class ReplySuggestionResult(BaseModel):
    """Structured reply recommendations (never auto-sent)."""

    contact: str
    style: ReplyStyle
    recommended_reply: str
    alternatives: list[str] = Field(default_factory=list)
    reasoning: str
    potential_issues: list[str] = Field(default_factory=list)
    manual_send_notice: str = Field(
        default="请确认并按需微调后手动发送，SocialMind 不会自动操作微信发送消息。",
    )


class GroupSummaryResult(BaseModel):
    """Structured summary for a group chat."""

    group_name: str
    message_count: int
    daily_summary: str
    tech_updates: list[str] = Field(default_factory=list)
    important_notices: list[str] = Field(default_factory=list)
    todos: list[str] = Field(default_factory=list)
    useful_links: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
