"""Unified Model Adapter interface supporting local and cloud LLM providers."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import httpx

from socialmind.config.settings import Settings
from socialmind.privacy.redactor import PrivacyRedactor


@dataclass(slots=True)
class ModelMessage:
    role: str  # system | user | assistant | tool
    content: str
    name: str | None = None
    tool_call_id: str | None = None


@dataclass(slots=True)
class ToolCallRequest:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ModelResponse:
    content: str
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    provider: str = "mock"
    model: str = "mock"
    prompt_tokens: int = 0
    completion_tokens: int = 0
    raw: dict[str, Any] = field(default_factory=dict)


class CloudSendBlockedError(PermissionError):
    """Raised when cloud LLM invocation is attempted while SOCIALMIND_ALLOW_CLOUD_SEND=false."""


class ModelAdapter(ABC):
    """Unified interface for all model providers."""

    is_cloud: bool = True

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.redactor = PrivacyRedactor()

    def _prepare_messages(self, messages: list[ModelMessage]) -> list[ModelMessage]:
        if self.is_cloud and not self.settings.allow_cloud_send:
            raise CloudSendBlockedError(
                f"Cloud provider '{self.settings.model_provider}' is blocked by privacy policy. "
                "Set SOCIALMIND_ALLOW_CLOUD_SEND=true in .env after reviewing data transfer scope, "
                "or switch to SOCIALMIND_MODEL_PROVIDER=ollama / mock."
            )
        if self.is_cloud and self.settings.redact_before_cloud:
            return [
                ModelMessage(
                    role=m.role,
                    content=self.redactor.redact(m.content).text,
                    name=m.name,
                    tool_call_id=m.tool_call_id,
                )
                for m in messages
            ]
        return messages

    @abstractmethod
    def generate(
        self,
        messages: list[ModelMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        response_format: str | None = None,
    ) -> ModelResponse:
        """Generate a completion or tool call response."""


class MockModelAdapter(ModelAdapter):
    """Deterministic local mock adapter for offline development, testing, and CI."""

    is_cloud = False

    def generate(
        self,
        messages: list[ModelMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        response_format: str | None = None,
    ) -> ModelResponse:
        joined = "\n".join(m.content for m in messages)
        prompt_tokens = max(1, len(joined) // 4)

        if response_format == "chat_analysis":
            payload = self._mock_chat_analysis(joined)
            content = json.dumps(payload, ensure_ascii=False)
        elif response_format == "reply_suggestion":
            payload = self._mock_reply_suggestion(joined)
            content = json.dumps(payload, ensure_ascii=False)
        elif response_format == "group_summary":
            payload = self._mock_group_summary(joined)
            content = json.dumps(payload, ensure_ascii=False)
        else:
            content = self._mock_general_chat(messages)

        return ModelResponse(
            content=content,
            provider="mock",
            model=self.settings.model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=max(1, len(content) // 4),
        )

    @staticmethod
    def _extract_sample_lines(text: str) -> list[tuple[str, str, str, str]]:
        # Format produced by ContextBuilder: [msg_id | 2026-12-01T10:00:00+00:00] Sender: Content
        pattern = re.compile(r"\[([^|\]]+)\s*\|\s*([^\]]+)\]\s*([^:\n]+):\s*(.+)")
        return pattern.findall(text)

    def _mock_chat_analysis(self, prompt: str) -> dict[str, Any]:
        lines = self._extract_sample_lines(prompt)
        citations = [
            {
                "message_id": mid.strip(),
                "timestamp": ts.strip(),
                "sender_name": sender.strip(),
                "excerpt": body.strip()[:80],
            }
            for mid, ts, sender, body in lines[:3]
        ]
        facts = [
            f"在 {c['timestamp']}，{c['sender_name']} 提到：「{c['excerpt']}」（消息ID: {c['message_id']}）。"
            for c in citations
        ] or ["当前检索范围内未找到匹配的聊天消息。"]
        return {
            "facts": facts,
            "observations": [
                f"本次上下文共纳入 {len(lines)} 条相关历史消息，互动围绕具体生活/工作安排展开。",
                "双方消息篇幅适中，存在明确的来回问答节奏。",
            ],
            "uncertain_inferences": [
                "（存在不确定性）对方近期回复内容偏具体事务，可能近期日程较紧，但不能仅凭文本断言其情绪或态度。"
            ],
            "suggestions": [
                "如果涉及历史约定（如周末见面或待办确认），建议直接用具体时间选项跟进，减少对方决策成本。",
                "回复时保持简洁自然，先回应对方刚提到的重点，再补充你的想法。",
            ],
            "citations": citations,
        }

    def _mock_reply_suggestion(self, prompt: str) -> dict[str, Any]:
        style_match = re.search(r"风格要求[：:]\s*(\S+)", prompt)
        style = style_match.group(1) if style_match else "自然"
        msg_match = re.search(r"对方最新消息[：:]\s*(.+)", prompt)
        latest = msg_match.group(1).strip() if msg_match else ""

        style_templates: dict[str, tuple[str, list[str]]] = {
            "自然": (
                "有空的，这周末下午都行，你想去哪边喝咖啡？",
                ["这周六下午比较空，你有想去的店吗？", "有空呀，你看周六还是周日方便？"],
            ),
            "幽默": (
                "必须有空，咖啡因告急了，正好找你续命，周六下午咋样？",
                ["档期已为你空出，地点你定，我负责准时出现。"],
            ),
            "简洁": (
                "有空，周六下午方便，地点你定？",
                ["可以，周六下午见？"],
            ),
            "真诚": (
                "有空的，正好最近也想找你聊聊，周六下午如果你方便的话一起喝杯咖啡吧。",
                ["有空呀，你最近忙完一阵了吧？这周末出来坐坐挺好的。"],
            ),
            "正式": (
                "你好，这周末下午我有空，方便的话我们可以约个时间见面聊。",
                ["可以的，您看周六下午两点左右是否合适？"],
            ),
            "轻松": (
                "有空啊，正好出来透透气，你想约周六还是周日？",
                ["妥妥的，周末下午随时可约～"],
            ),
            "高情商": (
                "有空呀，正好这两天也想着找你坐坐，你看周六下午顺路找家舒服点的店？",
                ["有空的！你定个离你近一点的地方就行，我过去挺方便。"],
            ),
        }
        rec, alts = style_templates.get(style, style_templates["自然"])
        if latest and "咖啡" not in latest and "周末" not in latest and "空" not in latest:
            rec = f"收到，关于「{latest[:20]}」我这边没问题，你看按之前聊的节奏来方便吗？"
            alts = [
                "明白，这件事我记下了，晚点整理好同步你。",
                "好的，没问题，有需要配合的地方随时说。",
            ]

        return {
            "recommended_reply": rec,
            "alternatives": alts,
            "reasoning": f"结合最近上下文与「{style}」风格，直接给出明确时间/态度反馈，避免客套废话和 AI 模板感。",
            "potential_issues": [
                "如果对方尚未确定具体时间，建议不要连续追问太多细节，给 1-2 个具体选项即可。"
            ],
        }

    def _mock_group_summary(self, prompt: str) -> dict[str, Any]:
        lines = self._extract_sample_lines(prompt)
        links = sorted(set(re.findall(r"https?://[^\s<>\"']+", prompt)))
        todos = [
            f"{sender.strip()}: {body.strip()[:60]}"
            for _, _, sender, body in lines
            if any(k in body for k in ("待办", "TODO", "记得", "周五", "提交", "确认", "截止"))
        ]
        notices = [
            f"{sender.strip()}: {body.strip()[:60]}"
            for _, _, sender, body in lines
            if any(k in body for k in ("通知", "提醒", "升级", "维护", "发布", "重要"))
        ]
        tech = [
            f"{sender.strip()}: {body.strip()[:60]}"
            for _, _, sender, body in lines
            if any(
                k in body.lower()
                for k in ("python", "agent", "llm", "rag", "sqlite", "github", "模型", "开源")
            )
        ]
        citations = [
            {
                "message_id": mid.strip(),
                "timestamp": ts.strip(),
                "sender_name": sender.strip(),
                "excerpt": body.strip()[:80],
            }
            for mid, ts, sender, body in lines[:4]
        ]
        return {
            "daily_summary": f"本次共汇总 {len(lines)} 条群聊消息，涵盖技术分享、通知提醒与协作事项。",
            "tech_updates": tech[:5],
            "important_notices": notices[:5],
            "todos": todos[:5],
            "useful_links": links[:10],
            "topics": ["技术动态", "协作与待办", "日常交流"],
            "citations": citations,
        }

    @staticmethod
    def _mock_general_chat(messages: list[ModelMessage]) -> str:
        last_user = next((m.content for m in reversed(messages) if m.role == "user"), "")
        return (
            "（当前运行在本地 Mock 模型模式，未向云端发送任何数据）\n"
            f"已收到你的请求：{last_user[:120]}\n"
            "如需启用真实大模型，请在 .env 中配置 SOCIALMIND_MODEL_PROVIDER（如 ollama / openai / gemini / deepseek / anthropic）及对应凭证。"
        )


class OpenAICompatibleAdapter(ModelAdapter):
    """Adapter for OpenAI, DeepSeek, and any OpenAI-compatible HTTP endpoint."""

    is_cloud = True

    def __init__(
        self, settings: Settings, *, base_url: str, api_key: str, provider_label: str
    ) -> None:
        super().__init__(settings)
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.provider_label = provider_label

    def generate(
        self,
        messages: list[ModelMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        response_format: str | None = None,
    ) -> ModelResponse:
        safe_messages = self._prepare_messages(messages)
        payload: dict[str, Any] = {
            "model": self.settings.model_name,
            "temperature": self.settings.model_temperature,
            "messages": [{"role": m.role, "content": m.content} for m in safe_messages],
        }
        if tools:
            payload["tools"] = tools
        if response_format:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        with httpx.Client(timeout=self.settings.model_timeout_seconds) as client:
            resp = client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        choice = data["choices"][0]["message"]
        tool_calls = [
            ToolCallRequest(
                id=tc.get("id", ""),
                name=tc["function"]["name"],
                arguments=json.loads(tc["function"].get("arguments") or "{}"),
            )
            for tc in choice.get("tool_calls") or []
        ]
        usage = data.get("usage") or {}
        return ModelResponse(
            content=choice.get("content") or "",
            tool_calls=tool_calls,
            provider=self.provider_label,
            model=self.settings.model_name,
            prompt_tokens=int(usage.get("prompt_tokens", 0)),
            completion_tokens=int(usage.get("completion_tokens", 0)),
            raw=data,
        )


class GeminiAdapter(ModelAdapter):
    """Adapter for Google Gemini REST API."""

    is_cloud = True

    def __init__(self, settings: Settings, api_key: str) -> None:
        super().__init__(settings)
        self.api_key = api_key

    def generate(
        self,
        messages: list[ModelMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        response_format: str | None = None,
    ) -> ModelResponse:
        safe_messages = self._prepare_messages(messages)
        system_parts = [m.content for m in safe_messages if m.role == "system"]
        contents = [
            {
                "role": "model" if m.role == "assistant" else "user",
                "parts": [{"text": m.content}],
            }
            for m in safe_messages
            if m.role != "system"
        ]
        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": self.settings.model_temperature},
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n".join(system_parts)}]}
        if response_format:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.model_name}:generateContent"
        )
        with httpx.Client(timeout=self.settings.model_timeout_seconds) as client:
            resp = client.post(url, params={"key": self.api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()

        candidates = data.get("candidates") or []
        parts = candidates[0]["content"]["parts"] if candidates else []
        text_out = "".join(p.get("text", "") for p in parts)
        usage = data.get("usageMetadata") or {}
        return ModelResponse(
            content=text_out,
            provider="gemini",
            model=self.settings.model_name,
            prompt_tokens=int(usage.get("promptTokenCount", 0)),
            completion_tokens=int(usage.get("candidatesTokenCount", 0)),
            raw=data,
        )


class AnthropicAdapter(ModelAdapter):
    """Adapter for Anthropic Messages API."""

    is_cloud = True

    def __init__(self, settings: Settings, api_key: str) -> None:
        super().__init__(settings)
        self.api_key = api_key

    def generate(
        self,
        messages: list[ModelMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        response_format: str | None = None,
    ) -> ModelResponse:
        safe_messages = self._prepare_messages(messages)
        system_text = "\n".join(m.content for m in safe_messages if m.role == "system")
        chat_msgs = [
            {"role": m.role, "content": m.content}
            for m in safe_messages
            if m.role in {"user", "assistant"}
        ]
        payload: dict[str, Any] = {
            "model": self.settings.model_name,
            "max_tokens": 2048,
            "temperature": self.settings.model_temperature,
            "messages": chat_msgs,
        }
        if system_text:
            payload["system"] = system_text

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        with httpx.Client(timeout=self.settings.model_timeout_seconds) as client:
            resp = client.post(
                "https://api.anthropic.com/v1/messages", headers=headers, json=payload
            )
            resp.raise_for_status()
            data = resp.json()

        content_blocks = data.get("content") or []
        text_out = "".join(b.get("text", "") for b in content_blocks if b.get("type") == "text")
        usage = data.get("usage") or {}
        return ModelResponse(
            content=text_out,
            provider="anthropic",
            model=self.settings.model_name,
            prompt_tokens=int(usage.get("input_tokens", 0)),
            completion_tokens=int(usage.get("output_tokens", 0)),
            raw=data,
        )


class OllamaAdapter(ModelAdapter):
    """Local Ollama adapter (zero cloud transfer)."""

    is_cloud = False

    def generate(
        self,
        messages: list[ModelMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        response_format: str | None = None,
    ) -> ModelResponse:
        payload: dict[str, Any] = {
            "model": self.settings.model_name,
            "stream": False,
            "options": {"temperature": self.settings.model_temperature},
            "messages": [{"role": m.role, "content": m.content} for m in messages],
        }
        if response_format:
            payload["format"] = "json"
        url = f"{self.settings.ollama_base_url.rstrip('/')}/api/chat"
        with httpx.Client(timeout=self.settings.model_timeout_seconds) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        return ModelResponse(
            content=data.get("message", {}).get("content", ""),
            provider="ollama",
            model=self.settings.model_name,
            prompt_tokens=int(data.get("prompt_eval_count", 0)),
            completion_tokens=int(data.get("eval_count", 0)),
            raw=data,
        )


def create_model_adapter(settings: Settings) -> ModelAdapter:
    """Factory that constructs the configured ModelAdapter."""
    provider = settings.model_provider
    if provider == "mock":
        return MockModelAdapter(settings)
    if provider == "ollama":
        return OllamaAdapter(settings)
    if provider == "openai":
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required when SOCIALMIND_MODEL_PROVIDER=openai")
        return OpenAICompatibleAdapter(
            settings,
            base_url="https://api.openai.com/v1",
            api_key=settings.openai_api_key,
            provider_label="openai",
        )
    if provider == "deepseek":
        if not settings.deepseek_api_key:
            raise ValueError("DEEPSEEK_API_KEY is required when SOCIALMIND_MODEL_PROVIDER=deepseek")
        return OpenAICompatibleAdapter(
            settings,
            base_url="https://api.deepseek.com/v1",
            api_key=settings.deepseek_api_key,
            provider_label="deepseek",
        )
    if provider == "openai_compatible":
        if not settings.openai_compatible_base_url or not settings.openai_compatible_api_key:
            raise ValueError(
                "OPENAI_COMPATIBLE_BASE_URL and OPENAI_COMPATIBLE_API_KEY are required for openai_compatible"
            )
        return OpenAICompatibleAdapter(
            settings,
            base_url=settings.openai_compatible_base_url,
            api_key=settings.openai_compatible_api_key,
            provider_label="openai_compatible",
        )
    if provider == "gemini":
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is required when SOCIALMIND_MODEL_PROVIDER=gemini")
        return GeminiAdapter(settings, api_key=settings.gemini_api_key)
    if provider == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY is required when SOCIALMIND_MODEL_PROVIDER=anthropic"
            )
        return AnthropicAdapter(settings, api_key=settings.anthropic_api_key)
    raise ValueError(f"Unsupported model provider: {provider}")
