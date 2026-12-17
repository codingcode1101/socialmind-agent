"""Phase 3 tests: WeChat 4.x exporters, rich message types, sidecar media, directory sync, BOM/CRLF, and privacy export."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from socialmind.adapters.data_sources.wechat import WeChatAdapter, detect_wechat_exporter
from socialmind.cli.app import app as cli_app
from socialmind.ingestion.importer import ChatImporter
from socialmind.privacy.exporter import PrivacyExporter
from socialmind.retrieval.retriever import SQLiteFTSRetriever
from socialmind.storage.database import Database


def test_wechat_exporters_and_rich_message_types(tmp_path: Path) -> None:
    db = Database(tmp_path / "wx.db")
    importer = ChatImporter(db)
    retriever = SQLiteFTSRetriever(db)
    try:
        rep_moect = importer.import_file(
            Path("examples/wechat_moect_sample.jsonl"), platform="wechat"
        )
        assert rep_moect.imported_count == 7
        assert rep_moect.error_count == 0

        msgs = retriever.get_recent("Alice", limit=20)
        by_id = {m.message_id: m for m in msgs}
        assert by_id["moect_001"].message_type == "text"
        assert by_id["moect_002"].message_type == "voice"
        assert "[语音转文字]" in by_id["moect_002"].content
        assert by_id["moect_003"].message_type == "image"
        assert "[图片内容]" in by_id["moect_003"].content
        assert by_id["moect_004"].message_type == "quote"
        assert by_id["moect_004"].reply_to == "moect_003"
        assert by_id["moect_005"].message_type == "link"
        assert "https://example.org/coffee-map" in by_id["moect_005"].content
        assert by_id["moect_006"].message_type == "file"
        assert "读书笔记_DDIA.pdf" in by_id["moect_006"].content
        assert by_id["moect_007"].message_type == "system"

        # WeFlow sample
        rep_wf = importer.import_file(Path("examples/wechat_weflow_sample.json"), platform="wechat")
        assert rep_wf.imported_count == 2
        wf_msgs = retriever.search(contact="AI工程实践群", query="FTS5")
        assert len(wf_msgs) == 1
        assert wf_msgs[0].reply_to == "wf_001"
        assert wf_msgs[0].metadata["exporter_format"] == "weflow"

        # wechat-chat-export schema detection
        wce_raw = {
            "chat_name": "产品群",
            "sender": "Eve",
            "time": "2026-12-17 09:00:00",
            "msg_type": "语音",
            "transcript": "今天下午三点同步进度",
        }
        assert detect_wechat_exporter(wce_raw) == "wechat_chat_export"
        norm = WeChatAdapter().normalize_record(wce_raw)
        assert norm.message_type == "voice"
        assert norm.content == "[语音转文字] 今天下午三点同步进度"
    finally:
        db.close()


def test_sidecar_media_windows_bom_crlf_and_directory_incremental_sync(tmp_path: Path) -> None:
    export_dir = tmp_path / "wechat_exports"
    export_dir.mkdir()

    # Sidecar transcript next to voice attachment
    voice_txt = export_dir / "voice_01.wav.txt"
    voice_txt.write_text("明天上午十点准时开会", encoding="utf-8-sig")

    # UTF-8 with BOM + Windows CRLF JSONL file
    bom_jsonl = export_dir / "dm_bom.jsonl"
    raw_lines = [
        json.dumps(
            {
                "msg_svr_id": "bom_1",
                "talker": "wxid_bom",
                "talker_name": "BomUser",
                "nickname": "BomUser",
                "CreateTime": 1765800000,
                "type": 34,
                "media_path": "voice_01.wav",
            },
            ensure_ascii=False,
        ),
        json.dumps(
            {
                "msg_svr_id": "bom_2",
                "talker": "wxid_bom",
                "talker_name": "BomUser",
                "nickname": "BomUser",
                "CreateTime": 1765800100,
                "type": 1,
                "StrContent": "我的临时测试手机号 13800138000，仅作脱敏测试",
            },
            ensure_ascii=False,
        ),
    ]
    bom_jsonl.write_bytes(("\ufeff" + "\r\n".join(raw_lines) + "\r\n").encode("utf-8"))

    db = Database(tmp_path / "dir.db")
    importer = ChatImporter(db)
    retriever = SQLiteFTSRetriever(db)
    try:
        b1 = importer.import_directory(export_dir, platform="wechat")
        assert b1.files_scanned == 2  # jsonl + voice_01.wav.txt (txt fails line pattern safely)
        assert b1.imported_count == 2

        # Second incremental run must import 0 new messages
        b2 = importer.import_directory(export_dir, platform="wechat")
        assert b2.imported_count == 0
        assert b2.duplicate_count == 2

        # Verify sidecar voice transcript was attached and indexed in FTS5
        voice_hits = retriever.search(contact="BomUser", query="准时开会")
        assert len(voice_hits) == 1
        assert "[语音转文字]" in voice_hits[0].content

        # Privacy-safe export (default redact=True masks phone number)
        exporter = PrivacyExporter()
        out_jsonl = tmp_path / "safe_export.jsonl"
        out_md = tmp_path / "safe_export.md"
        all_msgs = retriever.get_recent("BomUser", limit=10)
        er_jsonl = exporter.export_messages(
            contact="BomUser", messages=all_msgs, output_path=out_jsonl, redact=True
        )
        er_md = exporter.export_messages(
            contact="BomUser", messages=all_msgs, output_path=out_md, redact=True
        )
        assert er_jsonl.redacted_items_total == 1
        assert er_md.redacted_items_total == 1
        assert "13800138000" not in out_jsonl.read_text(encoding="utf-8")
        assert "[REDACTED_PHONE]" in out_md.read_text(encoding="utf-8")
    finally:
        db.close()


def test_phase3_cli_and_bulk_incremental_scale(tmp_path: Path, monkeypatch) -> None:
    bulk_dir = tmp_path / "bulk_raw"
    bulk_dir.mkdir()
    bulk_file = bulk_dir / "bulk_500.jsonl"
    lines = [
        json.dumps(
            {
                "talker": "wxid_scale",
                "talker_name": "ScaleContact",
                "nickname": "ScaleContact" if i % 2 == 0 else "Me",
                "CreateTime": 1765000000 + i * 60,
                "type": 1,
                "StrContent": f"批量测试消息第 {i} 条，包含关键词 SQLite",
            },
            ensure_ascii=False,
        )
        for i in range(500)
    ]
    bulk_file.write_text("\n".join(lines), encoding="utf-8")

    env_dir = tmp_path / "cli_p3"
    monkeypatch.setenv("SOCIALMIND_DATA_DIR", str(env_dir))
    monkeypatch.setenv("SOCIALMIND_DB_PATH", str(env_dir / "p3.db"))
    monkeypatch.setenv("SOCIALMIND_MEMORY_DIR", str(env_dir / "memory"))
    monkeypatch.setenv("SOCIALMIND_TRACE_DIR", str(env_dir / "traces"))
    monkeypatch.setenv("SOCIALMIND_MODEL_PROVIDER", "mock")

    runner = CliRunner()
    res_dir = runner.invoke(cli_app, ["import-dir", str(bulk_dir), "--platform", "wechat"])
    assert res_dir.exit_code == 0, res_dir.output
    assert "500" in res_dir.output

    # Re-run directory sync -> 500 duplicates skipped
    res_dir2 = runner.invoke(cli_app, ["import-dir", str(bulk_dir), "--platform", "wechat"])
    assert res_dir2.exit_code == 0
    assert "500" in res_dir2.output

    export_out = env_dir / "scale_safe.md"
    res_exp = runner.invoke(
        cli_app,
        ["export", "--contact", "ScaleContact", "--output", str(export_out)],
    )
    assert res_exp.exit_code == 0
    assert export_out.exists()

    res_guide = runner.invoke(cli_app, ["wechat-guide"])
    assert res_guide.exit_code == 0
    assert "Moect" in res_guide.output
