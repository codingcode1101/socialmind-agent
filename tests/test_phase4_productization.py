"""Phase 4 tests: Embedded Local-First Web UI, full REST API, MCP tool schemas, and Docker contracts."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from socialmind.agent.runtime import AgentRuntime
from socialmind.api.server import create_app
from socialmind.config.settings import Settings


def _make_runtime(tmp_path: Path) -> AgentRuntime:
    settings = Settings(
        SOCIALMIND_DATA_DIR=tmp_path,
        SOCIALMIND_DB_PATH=tmp_path / "p4.db",
        SOCIALMIND_MEMORY_DIR=tmp_path / "memory",
        SOCIALMIND_TRACE_DIR=tmp_path / "traces",
        SOCIALMIND_SKILLS_DIR=Path("skills"),
        SOCIALMIND_MODEL_PROVIDER="mock",
    )
    rt = AgentRuntime(settings)
    rt.importer.import_file(Path("examples/sample_chat.jsonl"))
    return rt


def test_web_ui_and_full_rest_api(tmp_path: Path) -> None:
    rt = _make_runtime(tmp_path)
    try:
        client = TestClient(create_app(rt))

        # 1. Embedded Web UI served locally without external CDN script dependencies
        ui = client.get("/")
        assert ui.status_code == 200
        assert "SocialMind" in ui.text
        assert "Local-First" in ui.text
        assert "http://" not in ui.text and "https://" not in ui.text

        # 2. Messages browse & search
        msgs = client.get("/contacts/Alice/messages", params={"query": "咖啡"})
        assert msgs.status_code == 200
        assert len(msgs.json()) >= 3

        # 3. Chat Analysis endpoint
        analysis = client.post("/analyze", json={"contact": "Alice", "days": 30})
        assert analysis.status_code == 200
        data = analysis.json()
        assert data["facts"] and data["citations"]

        # 4. Group Summary endpoint
        grp = client.post("/summarize", json={"group": "技术交流群"})
        assert grp.status_code == 200
        assert grp.json()["message_count"] == 3

        # 5. Manual memory add + PII rejection via API
        ok_mem = client.post(
            "/contacts/Alice/memory",
            json={"category": "interest", "content": "喜欢手冲耶加雪菲"},
        )
        assert ok_mem.status_code == 200

        bad_mem = client.post(
            "/contacts/Alice/memory",
            json={"category": "basic_info", "content": "手机号 13812345678"},
        )
        assert bad_mem.status_code == 400

        # 6. MCP tool schema discovery endpoint
        mcp_tools = client.get("/tools/mcp")
        assert mcp_tools.status_code == 200
        assert len(mcp_tools.json()) >= 13

        # 7. Cascade contact deletion via API
        deleted = client.delete("/contacts/Alice")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True
        assert client.delete("/contacts/Alice").status_code == 404
    finally:
        rt.close()


def test_docker_and_compose_security_contracts() -> None:
    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    assert "USER socialmind" in dockerfile
    assert "HEALTHCHECK" in dockerfile

    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    assert "127.0.0.1:8000:8000" in compose
    assert "./data:/app/data" in compose

    dockerignore = Path(".dockerignore").read_text(encoding="utf-8")
    assert ".env" in dockerignore
    assert "*.db" in dockerignore
    assert "data/raw/*" in dockerignore
