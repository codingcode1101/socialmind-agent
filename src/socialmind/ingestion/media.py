"""Pluggable media processor hooks for voice transcription and image description/OCR.

Core SocialMind stays lightweight with zero mandatory ML dependencies. Users or plugins
can supply custom local Whisper / VLM processors by subclassing MediaProcessor.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from socialmind.schemas.message import Message


class MediaProcessor(ABC):
    """Interface for enriching image/voice messages with local text representations."""

    @abstractmethod
    def process(self, message: Message, *, base_dir: Path | None = None) -> Message:
        """Return an enriched copy or updated Message."""


class SidecarMediaProcessor(MediaProcessor):
    """Default lightweight processor that reads sidecar `.txt` transcripts/captions if present.

    For example, if an exporter saves `voice_001.wav` alongside `voice_001.wav.txt` or
    `voice_001.txt`, this processor attaches that local transcript automatically.
    """

    def process(self, message: Message, *, base_dir: Path | None = None) -> Message:
        if message.message_type not in {"voice", "image"} or not message.attachment_path:
            return message

        att = Path(message.attachment_path)
        if not att.is_absolute() and base_dir is not None:
            att = base_dir / att

        sidecar_candidates = [
            att.with_suffix(att.suffix + ".txt"),
            att.with_suffix(".txt"),
        ]
        for sidecar in sidecar_candidates:
            if sidecar.is_file():
                text = sidecar.read_text(encoding="utf-8-sig").strip()
                if text:
                    prefix = "[语音转文字]" if message.message_type == "voice" else "[图片内容]"
                    if prefix not in message.content:
                        message.content = f"{prefix} {text}"
                    message.metadata["sidecar_text_path"] = str(sidecar)
                break
        return message
