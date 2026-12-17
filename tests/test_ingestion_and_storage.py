"""Tests for multi-format ingestion, platform adapters, SQLite+FTS5 retrieval, and cascade deletion."""

from __future__ import annotations

import json
from pathlib import Path

from socialmind.adapters.data_sources import DiscordAdapter, TelegramAdapter, WeChatAdapter
from socialmind.ingestion.importer import ChatImporter
from socialmind.memory.manager import MemoryManager
from socialmind.retrieval.retriever import SQLiteFTSRetriever
from socialmind.storage.database import Database


def test_import_all_five_formats_and_dedup(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    importer = ChatImporter(db)

    # 1. JSONL (including 1 malformed line to verify error isolation)
    jsonl_file = tmp_path / "chat.jsonl"
    jsonl_file.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "message_id": "j1",
                        "platform": "wechat",
                        "conversation_id": "dm_alice",
                        "conversation_name": "Alice",
                        "sender_id": "alice",
                        "sender_name": "Alice",
                        "timestamp": "2026-12-10T10:00:00+08:00",
                        "content": "周末去喝手冲咖啡吗？",
                    },
                    ensure_ascii=False,
                ),
                "{bad json line",
                json.dumps(
                    {
                        "message_id": "j2",
                        "platform": "wechat",
                        "conversation_id": "dm_alice",
                        "conversation_name": "Alice",
                        "sender_id": "me",
                        "sender_name": "Me",
                        "timestamp": "2026-12-10T10:05:00+08:00",
                        "content": "好呀，周六下午有空！",
                    },
                    ensure_ascii=False,
                ),
            ]
        ),
        encoding="utf-8",
    )
    rep1 = importer.import_file(jsonl_file)
    assert rep1.file_format == "jsonl"
    assert rep1.imported_count == 2
    assert rep1.error_count == 1
    assert rep1.duplicate_count == 0

    # Re-importing the same file should skip duplicates incrementally
    rep1_dup = importer.import_file(jsonl_file)
    assert rep1_dup.imported_count == 0
    assert rep1_dup.duplicate_count == 2

    # 2. JSON
    json_file = tmp_path / "group.json"
    json_file.write_text(
        json.dumps(
            {
                "id": "grp_1",
                "name": "技术交流群",
                "messages": [
                    {
                        "message_id": "g1",
                        "sender_id": "bob",
                        "sender_name": "Bob",
                        "timestamp": "2026-12-11T09:00:00+08:00",
                        "content": "SQLite FTS5 performance benchmark shared.",
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    rep2 = importer.import_file(json_file, is_group=True)
    assert rep2.file_format == "json"
    assert rep2.imported_count == 1

    # 3. CSV
    csv_file = tmp_path / "dm_bob.csv"
    csv_file.write_text(
        "message_id,conversation_id,conversation_name,sender_id,sender_name,timestamp,content\n"
        "c1,dm_bob,Bob,bob,Bob,2026-12-12 11:00:00,一起打羽毛球吗\n"
        "c2,dm_bob,Bob,me,Me,2026-12-12 11:03:00,我来订周六的场地\n",
        encoding="utf-8",
    )
    rep3 = importer.import_file(csv_file)
    assert rep3.file_format == "csv"
    assert rep3.imported_count == 2

    # 4. TXT
    txt_file = tmp_path / "carol.txt"
    txt_file.write_text(
        "[2026-12-13 15:00:00] Carol: 帮我看一下这份简历\n"
        "[2026-12-13 15:10:00] Me: 收到，今晚发你修改意见\n",
        encoding="utf-8",
    )
    rep4 = importer.import_file(txt_file, conversation_id="dm_carol", conversation_name="Carol")
    assert rep4.file_format == "txt"
    assert rep4.imported_count == 2

    # 5. Markdown
    md_file = tmp_path / "dave.md"
    md_file.write_text(
        "# Dave\n\n"
        "- **[2026-12-14 08:30:00] Dave**: 早上好，项目进展如何？\n"
        "- **[2026-12-14 08:35:00] Me**: 核心模块已经跑通了。\n",
        encoding="utf-8",
    )
    rep5 = importer.import_file(md_file, conversation_id="dm_dave")
    assert rep5.file_format == "markdown"
    assert rep5.imported_count == 2


def test_time_range_filter_retrieval_context_stats_and_cascade_delete(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    importer = ChatImporter(db)
    retriever = SQLiteFTSRetriever(db)
    mem_mgr = MemoryManager(db, tmp_path / "memory")

    sample = Path("examples/sample_chat.jsonl")
    rep = importer.import_file(
        sample,
        start_time="2026-12-12T00:00:00+08:00",
        end_time="2026-12-17T23:59:59+08:00",
    )
    assert rep.imported_count == 8
    assert rep.filtered_out_count == 2

    # CJK search
    coffee_hits = retriever.search(contact="Alice", query="咖啡")
    assert len(coffee_hits) == 2

    # English FTS5 search in group
    fts_hits = retriever.search(contact="技术交流群", query="SQLite")
    assert len(fts_hits) == 1

    # Message surrounding context
    ctx = retriever.get_context("m_alice_005", before=1, after=1)
    assert [m.message_id for m in ctx] == ["m_alice_004", "m_alice_005", "m_alice_006"]

    # Objective statistics
    stats = retriever.get_statistics("Alice")
    assert stats is not None
    assert stats.total_messages == 5
    assert stats.messages_by_sender["Alice"] == 3
    assert stats.messages_by_sender["Me"] == 2

    # Cascade delete removes messages, FTS5 entries, memories, and Markdown view
    mem_mgr.add_or_update_memory(
        contact="Alice",
        category="interest",
        content="喜欢手冲咖啡",
        source_message_ids=["m_alice_005"],
    )
    md_path = tmp_path / "memory" / "dm_alice.md"
    assert md_path.exists()

    deleted = db.delete_contact_cascade("Alice")
    mem_mgr.remove_contact_markdown("dm_alice")
    assert deleted["deleted"] is True
    assert deleted["deleted_messages"] == 5
    assert deleted["deleted_memories"] == 1
    assert retriever.search(contact="Alice", query="咖啡") == []
    assert not md_path.exists()


def test_platform_adapters_normalization() -> None:
    wx = WeChatAdapter().normalize_record(
        {
            "msg_svr_id": "wx_1",
            "talker": "12345@chatroom",
            "room_name": "产品讨论群",
            "nickname": "Eve",
            "CreateTime": 1765800000,
            "StrContent": "明天上午十点评审",
        }
    )
    assert wx.platform == "wechat"
    assert wx.is_group is True
    assert wx.conversation_name == "产品讨论群"

    tg = TelegramAdapter().normalize_record(
        {
            "id": 99,
            "from": "Frank",
            "from_id": "user99",
            "date": "2026-12-15T12:00:00",
            "text": ["Hello ", {"type": "link", "text": "https://example.com"}],
        },
        default_conversation_id="tg_frank",
    )
    assert tg.platform == "telegram"
    assert "https://example.com" in tg.content

    dc = DiscordAdapter().normalize_record(
        {
            "id": "dc_42",
            "author": {"id": "a1", "nickname": "Grace"},
            "timestamp": "2026-12-15T13:00:00Z",
            "content": "PR is ready for review",
        },
        default_conversation_id="dc_dev",
    )
    assert dc.platform == "discord"
    assert dc.sender_name == "Grace"
