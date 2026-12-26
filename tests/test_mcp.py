"""The /mcp contract: exact path, deployed host, typed tools, per-user token."""
import pytest
pytest.importorskip("mcp")
pytest.importorskip("google.genai")
from fastapi.testclient import TestClient

from Backend.main import app


def test_mcp_contract():
    with TestClient(app, base_url="http://deployed.example.com") as client:
        token = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Hyderabad", "budget": 500}).json()["token"]
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}

        def rpc(method, params):
            r = client.post("/mcp", headers=headers, follow_redirects=False,
                            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
            assert r.status_code == 200, r.text
            return r.text

        assert rpc("tools/list", {}).count('"outputSchema"') >= 11
        assert "cart" in rpc("tools/call", {"name": "view_cart", "arguments": {}})
        bad = rpc("tools/call", {"name": "place_order", "arguments": {"confirmation_id": "fake"}})
        assert "error" in bad and "order_id" not in bad.split('"structuredContent"')[1]
