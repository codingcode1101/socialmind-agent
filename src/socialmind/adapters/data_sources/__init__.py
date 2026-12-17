from socialmind.adapters.data_sources.base import DataSourceAdapter
from socialmind.adapters.data_sources.discord import DiscordAdapter
from socialmind.adapters.data_sources.telegram import TelegramAdapter
from socialmind.adapters.data_sources.wechat import WeChatAdapter

ADAPTERS: dict[str, type[DataSourceAdapter]] = {
    "wechat": WeChatAdapter,
    "telegram": TelegramAdapter,
    "discord": DiscordAdapter,
}


def get_data_source_adapter(platform: str | None) -> DataSourceAdapter:
    """Return a platform adapter, defaulting to WeChatAdapter for generic flexible mapping."""
    if platform and platform.lower() in ADAPTERS:
        return ADAPTERS[platform.lower()]()
    return WeChatAdapter()


__all__ = [
    "DataSourceAdapter",
    "DiscordAdapter",
    "TelegramAdapter",
    "WeChatAdapter",
    "get_data_source_adapter",
]
