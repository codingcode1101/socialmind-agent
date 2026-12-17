"""Skill discovery and loading for model-agnostic SKILL.md modules."""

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
    """Discovers and loads SKILL.md files under the skills/ directory."""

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
