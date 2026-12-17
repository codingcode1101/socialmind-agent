"""Phase 2 tests: incremental memory extraction, Markdown sync, interaction analytics, multi-step AgentLoop, and evals."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from socialmind.adapters.models.base import (
    ModelAdapter,
    ModelMessage,
    ModelResponse,
    ToolCallRequest,
)
from socialmind.agent.runtime import AgentRuntime
from socialmind.api.server import create_app
from socialmind.cli.app import app as cli_app
from socialmind.config.settings import Settings
from socialmind.evaluation.runner import run_eval_suite


class _FakeToolCallingModel(ModelAdapter):
    """Deterministic fake model that triggers multi-step tool calls (read -> write -> answer)."""

    is_cloud = False

    def __init__(self, settings: Settings, *, trigger_write: bool = False) -> None:
        super().__init__(settings)
        self.calls = 0
        self.trigger_write = trigger_write

    def generate(
        self,
        messages: list[ModelMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        response_format: str | None = None,
    ) -> ModelResponse:
        self.calls += 1
        if self.calls == 1:
            return ModelResponse(
                content="",
                tool_calls=[
                    ToolCallRequest(
                        id="tc_1",
                        name="get_contact_profile",
                        arguments={"contact": "Alice"},
                    )
                ],
                prompt_tokens=100,
                completion_tokens=20,
            )
        if self.calls == 2 and self.trigger_write:
            return ModelResponse(
                content="",
                tool_calls=[
                    ToolCallRequest(
                        id="tc_2",
                        name="update_contact_memory",
                        arguments={
                            "contact": "Alice",
                            "category": "interest",
                            "content": "喜欢手冲咖啡",
                        },
                    )
                ],
                prompt_tokens=120,
                completion_tokens=25,
            )
        return ModelResponse(
            content="已完成多步工具调用与综合分析。",
            prompt_tokens=150,
            completion_tokens=30,
        )


def _make_runtime(tmp_path: Path, *, model: ModelAdapter | None = None) -> AgentRuntime:
    settings = Settings(
        SOCIALMIND_DATA_DIR=tmp_path,
        SOCIALMIND_DB_PATH=tmp_path / "p2.db",
        SOCIALMIND_MEMORY_DIR=tmp_path / "memory",
        SOCIALMIND_TRACE_DIR=tmp_path / "traces",
        SOCIALMIND_SKILLS_DIR=Path("skills"),
        SOCIALMIND_MODEL_PROVIDER="mock",
    )
    rt = AgentRuntime(settings, model=model)
    rt.importer.import_file(Path("examples/sample_chat.jsonl"))
    return rt


def test_incremental_memory_extraction_pii_guard_and_markdown_sync(tmp_path: Path) -> None:
    rt = _make_runtime(tmp_path)
    try:
        # 1. Incremental extraction
        rep1 = rt.extract_contact_memory("Alice")
        assert rep1.scanned_messages == 7
        assert rep1.extracted_count >= 2
        assert rep1.skipped_sensitive_count == 0

        # Second run should deduplicate cleanly
        rep2 = rt.extract_contact_memory("Alice")
        assert rep2.extracted_count == 0
        assert rep2.deduplicated_count == rep1.extracted_count

        # 2. Direct manual PII storage is rejected by default
        with pytest.raises(ValueError, match="sensitive personal information"):
            rt.memory_manager.add_or_update_memory(
                contact="Alice",
                category="basic_info",
                content="手机号 13812345678",
            )

        # 3. Human edit of Markdown view -> sync back to SQLite
        md_file = tmp_path / "memory" / "dm_alice.md"
        assert md_file.exists()
        original = md_file.read_text(encoding="utf-8")
        edited = (
            original
            + "\n## shared_topic\n- 周末喜欢去安静的咖啡馆看书\n- 身份证 32010219990101123X\n"
        )
        md_file.write_text(edited, encoding="utf-8")

        sync_res = rt.memory_manager.sync_from_markdown("Alice")
        assert sync_res["upserted"] >= 3
        assert sync_res["skipped_invalid"] == 1  # PII line rejected during sync

        all_mems = rt.memory_manager.get_contact_memories("Alice")
        contents = [m.content for m in all_mems]
        assert "周末喜欢去安静的咖啡馆看书" in contents
        assert not any("32010219990101123X" in c for c in contents)
    finally:
        rt.close()


def test_deep_interaction_analytics_and_markdown_export(tmp_path: Path) -> None:
    rt = _make_runtime(tmp_path)
    try:
        report = rt.analyze_interaction("Alice")
        assert report.total_messages == 7
        assert report.active_days == 4
        assert "Alice" in report.messages_by_sender
        assert "Me" in report.reply_delays
        assert report.reply_delays["Me"].median_seconds > 0
        assert "#" in report.render_ascii_chart()
        md = report.render_markdown()
        assert "社交互动分析报告" in md
        assert "不得直接等同于对方的好感程度" in md
    finally:
        rt.close()


def test_multistep_agent_loop_hitl_approval_and_working_memory(tmp_path: Path) -> None:
    settings = Settings(
        SOCIALMIND_DATA_DIR=tmp_path,
        SOCIALMIND_DB_PATH=tmp_path / "loop.db",
        SOCIALMIND_MEMORY_DIR=tmp_path / "memory",
        SOCIALMIND_TRACE_DIR=tmp_path / "traces",
        SOCIALMIND_SKILLS_DIR=Path("skills"),
        SOCIALMIND_MODEL_PROVIDER="mock",
    )

    # Multi-step read tool -> final response
    fake_read = _FakeToolCallingModel(settings, trigger_write=False)
    rt = _make_runtime(tmp_path, model=fake_read)
    try:
        session = rt.create_session()
        st = rt.chat("请深度核查一下这个联系人的基础档案", session=session)
        assert st.status == "completed"
        assert len(st.steps) == 2
        assert st.steps[0].tool_name == "get_contact_profile"
        assert st.total_tokens > 0
        assert len(session.turns) == 1
    finally:
        rt.close()

    # Multi-step write tool paused by Human-in-the-loop approval callback
    fake_write = _FakeToolCallingModel(settings, trigger_write=True)
    rt2 = _make_runtime(tmp_path, model=fake_write)
    try:
        st_paused = rt2.chat(
            "帮我把新发现写进档案",
            require_write_approval=lambda tool_name, args: False,
        )
        assert st_paused.status == "waiting_human"
        assert "update_contact_memory" in st_paused.final_answer
    finally:
        rt2.close()


def test_phase2_cli_fastapi_and_eval_suite(tmp_path: Path, monkeypatch) -> None:
    rt = _make_runtime(tmp_path)
    try:
        client = TestClient(create_app(rt))
        assert client.get("/skills").status_code == 200
        assert len(client.get("/skills").json()) >= 8

        inter = client.get("/contacts/Alice/interaction")
        assert inter.status_code == 200
        assert inter.json()["total_messages"] == 7

        ext = client.post("/contacts/Alice/memory/extract")
        assert ext.status_code == 200
        assert ext.json()["extracted_count"] >= 2
    finally:
        rt.close()

    # CLI Phase 2 commands
    cli_dir = tmp_path / "cli_env"
    monkeypatch.setenv("SOCIALMIND_DATA_DIR", str(cli_dir))
    monkeypatch.setenv("SOCIALMIND_DB_PATH", str(cli_dir / "cli.db"))
    monkeypatch.setenv("SOCIALMIND_MEMORY_DIR", str(cli_dir / "memory"))
    monkeypatch.setenv("SOCIALMIND_TRACE_DIR", str(cli_dir / "traces"))
    monkeypatch.setenv("SOCIALMIND_MODEL_PROVIDER", "mock")

    runner = CliRunner()
    assert runner.invoke(cli_app, ["import", "examples/sample_chat.jsonl"]).exit_code == 0
    assert runner.invoke(cli_app, ["memory", "extract", "--contact", "Alice"]).exit_code == 0
    assert runner.invoke(cli_app, ["memory", "sync", "--contact", "Alice"]).exit_code == 0
    export_md = cli_dir / "alice_interaction.md"
    res_inter = runner.invoke(
        cli_app,
        ["interaction", "--contact", "Alice", "--export", str(export_md)],
    )
    assert res_inter.exit_code == 0
    assert export_md.exists()
    assert runner.invoke(cli_app, ["skills"]).exit_code == 0

    # Full 9-dimension regression eval suite
    eval_report = run_eval_suite("evals/cases.json")
    assert eval_report.passed, eval_report.to_summary_text()
