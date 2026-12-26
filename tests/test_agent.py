"""Streaming and stored confirmation state, with the model and MCP calls faked."""
from Backend import pending
from Backend.database import create_tables


def test_pending_preview_survives_in_database():
    create_tables()
    pending.save("k", {"id": "abc", "total": 2500, "first_yes": False})
    assert pending.load("k") == {"id": "abc", "total": 2500, "first_yes": False}
    pending.save("k", None)
    assert pending.load("k") is None


def test_stream_endpoint_sends_done_event():
    import pytest
    pytest.importorskip("mcp")
    pytest.importorskip("google.genai")
    from fastapi.testclient import TestClient
    from Backend.main import app

    client = TestClient(app)
    r = client.post("/api/genie/chat/stream", json={"message": "something nice"},
                    headers={"Authorization": "Bearer x"})
    assert '"type": "done"' in r.text
