"""Tool Registry with Pydantic input validation, structured outputs, and permission checks."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from socialmind.agent.state import PermissionManager


class ToolResult(BaseModel):
    """Standardized tool execution envelope."""

    tool_name: str
    ok: bool
    data: Any = None
    error: str | None = None


@dataclass(slots=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: type[BaseModel]
    handler: Callable[[BaseModel], Any]
    is_write: bool = False

    def to_openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.input_schema.model_json_schema(),
            },
        }

    def to_mcp_schema(self) -> dict[str, Any]:
        """Reserved conversion helper for future MCP server exposure."""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema.model_json_schema(),
        }


class ToolRegistry:
    """Central registry for discovering, validating, and invoking Agent tools."""

    def __init__(self, permission_manager: PermissionManager | None = None) -> None:
        self._tools: dict[str, ToolDefinition] = {}
        self.permissions = permission_manager or PermissionManager()

    def register(self, tool: ToolDefinition) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def list_tools(self) -> list[ToolDefinition]:
        return list(self._tools.values())

    def openai_schemas(self) -> list[dict[str, Any]]:
        return [t.to_openai_schema() for t in self._tools.values()]

    def execute(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
        *,
        origin: str = "user",
    ) -> ToolResult:
        tool = self._tools.get(name)
        if not tool:
            return ToolResult(tool_name=name, ok=False, error=f"Unknown tool: {name}")

        allowed, reason = self.permissions.check_tool_permission(
            name,
            is_write=tool.is_write,
            origin=origin,
        )
        if not allowed:
            return ToolResult(tool_name=name, ok=False, error=reason)

        try:
            validated = tool.input_schema.model_validate(arguments or {})
        except ValidationError as exc:
            return ToolResult(tool_name=name, ok=False, error=f"Invalid arguments: {exc}")

        try:
            result = tool.handler(validated)
            if isinstance(result, BaseModel):
                payload: Any = result.model_dump(mode="json")
            elif isinstance(result, list):
                payload = [
                    item.model_dump(mode="json") if isinstance(item, BaseModel) else item
                    for item in result
                ]
            else:
                payload = result
            return ToolResult(tool_name=name, ok=True, data=payload)
        except Exception as exc:
            return ToolResult(tool_name=name, ok=False, error=str(exc))
