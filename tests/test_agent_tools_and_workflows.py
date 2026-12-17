"""Integration tests for Agent Harness, Tools, Skills, Workflows, FastAPI, and CLI."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from socialmind.agent.runtime import AgentRuntime
from socialmind.api.server import create_app
from socialmind.cli.app import app as cli_app
from socialmind.config.settings import Settings
from socialmind.schemas.analysis import ReplyRequest


def _make_runtime(tmp_path: Path) -> AgentRuntime:
    settings = Settings(
        SOCIALMIND_DATA_DIR=tmp_path,
        SOCIALMIND_DB_PATH=tmp_path / "socialmind.db",
        SOCIALMIND_MEMORY_DIR=tmp_path / "memory",
        SOCIALMIND_TRACE_DIR=tmp_path / "traces",
        SOCIALMIND_SKILLS_DIR=Path("skills"),
        SOCIALMIND_MODEL_PROVIDER="mock",
    )
    rt = AgentRuntime(settings)
    rt.importer.import_file(Path("examples/sample_chat.jsonl"))
    return rt


def test_tools_registry_skills_and_permissions(tmp_path: Path) -> None:
    rt = _make_runtime(tmp_path)

    tool_names = {t.name for t in rt.tools.list_tools()}
    expected_tools = {
        "import_messages",
        "search_messages",
        "get_recent_messages",
        "get_message_context",
        "get_contact_profile",
        "get_contact_memory",
        "update_contact_memory",
        "get_conversation_statistics",
        "extract_events",
        "extract_commitments",
        "search_group_messages",
        "generate_reply",
        "summarize_conversation",
    }
    assert expected_tools.issubset(tool_names)

    # Validation error handling
    bad = rt.tools.execute("get_recent_messages", {"limit": -5})
    assert bad.ok is False
    assert "Invalid arguments" in (bad.error or "")

    # Untrusted chat content cannot invoke tools
    blocked = rt.tools.execute("search_messages", {"contact": "Alice"}, origin="untrusted_chat")
    assert blocked.ok is False
    assert "Untrusted chat content" in (blocked.error or "")

    # MCP schema export reserved and valid
    mcp_schema = rt.tools.get("search_messages").to_mcp_schema()  # type: ignore[union-attr]
    assert mcp_schema["name"] == "search_messages"
    assert "inputSchema" in mcp_schema

    # All 8 SKILL.md files discovered
    skill_names = {s.name for s in rt.skills.list_skills()}
    assert {
        "chat-analysis",
        "reply-generation",
        "contact-memory",
        "interaction-analysis",
        "group-summary",
        "communication-review",
        "event-extraction",
        "context-retrieval",
    }.issubset(skill_names)


def test_analysis_reply_memory_group_and_interactive_agent(tmp_path: Path) -> None:
    rt = _make_runtime(tmp_path)

    # 1. Chat Analysis
    analysis = rt.analysis_engine.analyze_conversation(contact="Alice", days=30)
    assert analysis.facts
    assert analysis.observations
    assert analysis.uncertain_inferences
    assert analysis.suggestions
    assert analysis.citations

    # 2. Reply Assistant across styles
    for style in ("自然", "幽默", "简洁", "高情商"):
        reply = rt.analysis_engine.generate_reply(
            ReplyRequest(contact="Alice", latest_message="周末有空一起喝咖啡吗？", style=style)  # type: ignore[arg-type]
        )
        assert reply.recommended_reply
        assert reply.alternatives
        assert "手动发送" in reply.manual_send_notice

    # 3. Contact Memory + dedup + Markdown sync
    m1 = rt.memory_manager.add_or_update_memory(
        contact="Alice",
        category="interest",
        content="喜欢安静的手冲咖啡店",
        source_message_ids=["m_alice_005"],
    )
    m2 = rt.memory_manager.add_or_update_memory(
        contact="Alice",
        category="interest",
        content="喜欢安静的手冲咖啡店",
        source_message_ids=["m_alice_007"],
    )
    assert m1.memory_id == m2.memory_id
    assert sorted(m2.source_message_ids) == ["m_alice_005", "m_alice_007"]
    assert (tmp_path / "memory" / "dm_alice.md").exists()

    # 4. Group Summary
    grp = rt.analysis_engine.summarize_group(group="技术交流群")
    assert grp.message_count == 3
    assert "https://example.org/agent-evals-guide" in grp.useful_links
    assert grp.todos
    assert grp.important_notices

    # 5. Multi-turn interactive Agent & trace persistence
    turn1 = rt.chat("帮我总结一下最近和 Alice 的聊天。")
    assert turn1.status == "completed"
    assert turn1.active_contact == "Alice"
    assert "客观事实" in turn1.final_answer

    turn2 = rt.chat("那我接下来应该怎么回复？", active_contact=turn1.active_contact)
    assert turn2.status == "completed"
    assert "推荐回复" in turn2.final_answer

    trace_files = list((tmp_path / "traces").glob("*.jsonl"))
    assert len(trace_files) == 1


def test_fastapi_endpoints(tmp_path: Path) -> None:
    rt = _make_runtime(tmp_path)
    client = TestClient(create_app(rt))

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    contacts = client.get("/contacts")
    assert contacts.status_code == 200
    assert len(contacts.json()) == 2

    reply = client.post(
        "/reply",
        json={"contact": "Alice", "latest_message": "周末有空吗", "style": "自然"},
    )
    assert reply.status_code == 200
    assert "recommended_reply" in reply.json()


def test_cli_end_to_end(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SOCIALMIND_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SOCIALMIND_DB_PATH", str(tmp_path / "cli.db"))
    monkeypatch.setenv("SOCIALMIND_MEMORY_DIR", str(tmp_path / "memory"))
    monkeypatch.setenv("SOCIALMIND_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("SOCIALMIND_MODEL_PROVIDER", "mock")

    runner = CliRunner()
    res_imp = runner.invoke(cli_app, ["import", "examples/sample_chat.jsonl"])
    assert res_imp.exit_code == 0, res_imp.output
    assert "10" in res_imp.output

    res_contacts = runner.invoke(cli_app, ["contacts"])
    assert res_contacts.exit_code == 0
    assert "Alice" in res_contacts.output

    res_search = runner.invoke(cli_app, ["search", "--contact", "Alice", "--query", "周末"])
    assert res_search.exit_code == 0
    assert "周末" in res_search.output

    res_analyze = runner.invoke(cli_app, ["analyze", "--contact", "Alice", "--days", "30"])
    assert res_analyze.exit_code == 0
    assert "客观事实" in res_analyze.output

    res_reply = runner.invoke(
        cli_app,
        ["reply", "--contact", "Alice", "--message", "周末有空一起喝咖啡吗？", "--style", "自然"],
    )
    assert res_reply.exit_code == 0
    assert "推荐回复" in res_reply.output

    res_sum = runner.invoke(cli_app, ["summarize", "--group", "技术交流群"])
    assert res_sum.exit_code == 0
    assert "技术交流群" in res_sum.output
