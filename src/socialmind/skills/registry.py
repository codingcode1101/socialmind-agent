"""Skill discovery, loading, and intent-based matching for model-agnostic SKILL.md modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(slots=True)
class SkillSpec:
    """Loaded metadata and instructions from a SKILL.md file."""

    name: str
    description: str
    path: Path
    body: str
    metadata: dict[str, Any] = field(default_factory=dict)


class SkillRegistry:
    """Discovers, loads, and routes SKILL.md files under the skills/ directory."""

    _INTENT_KEYWORDS: dict[str, tuple[str, ...]] = {
        "reply-generation": ("怎么回复", "回复建议", "帮我回", "怎么回", "回消息"),
        "group-summary": ("群聊", "群里", "技术交流群", "每日摘要", "群总结"),
        "interaction-analysis": ("互动", "回复时间", "频率", "主动", "统计", "趋势"),
        "contact-memory": ("记忆", "画像", "兴趣", "偏好", "记住"),
        "event-extraction": ("答应", "承诺", "待办", "约好", "约定", "没完成", "事件"),
        "communication-review": ("沟通习惯", "改进", "复盘", "表达问题"),
        "context-retrieval": ("找", "搜", "提到", "讨论过", "上下文"),
        "chat-analysis": ("总结", "分析", "最近聊天", "变化"),
    }

    def __init__(self, skills_dir: Path | str) -> None:
        self.skills_dir = Path(skills_dir)
        self._skills: dict[str, SkillSpec] = {}
        self.reload()

    def reload(self) -> None:
        self._skills.clear()
        if not self.skills_dir.exists():
            return
        for skill_file in sorted(self.skills_dir.rglob("SKILL.md")):
            spec = self._parse_skill_file(skill_file)
            if spec:
                self._skills[spec.name] = spec

    @staticmethod
    def _parse_skill_file(path: Path) -> SkillSpec | None:
        raw = path.read_text(encoding="utf-8")
        meta: dict[str, Any] = {}
        body = raw
        if raw.startswith("---"):
            parts = raw.split("---", 2)
            if len(parts) == 3:
                parsed = yaml.safe_load(parts[1]) or {}
                if isinstance(parsed, dict):
                    meta = parsed
                body = parts[2].strip()
        name = str(meta.get("name") or path.parent.name)
        description = str(meta.get("description") or "")
        return SkillSpec(
            name=name,
            description=description,
            path=path,
            body=body,
            metadata=meta,
        )

    def list_skills(self) -> list[SkillSpec]:
        return list(self._skills.values())

    def get(self, name: str) -> SkillSpec | None:
        return self._skills.get(name)

    def match_skill(self, query: str) -> SkillSpec | None:
        """Select the best matching SkillSpec for a natural language query."""
        q_lower = query.lower()
        for skill_name, keywords in self._INTENT_KEYWORDS.items():
            if skill_name in self._skills and any(k in q_lower for k in keywords):
                return self._skills[skill_name]
        return None
