"""Authenticated MCP Streamable HTTP contract and checkout smoke test.

Requires the backend to be running and `mcp` installed:
    python scripts/mcp_smoke_test.py --url http://127.0.0.1:8000/mcp
"""
import argparse
import asyncio
import json
import urllib.request

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


def get_token(base_url):
    payload = json.dumps({"diet": "veg", "allergens": [], "city": "Hyderabad", "budget": 10000}).encode()
    request = urllib.request.Request(
        base_url.rstrip("/") + "/api/eval/token", data=payload,
        headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())["token"]


def payload_of(result):
    structured = getattr(result, "structuredContent", None)
    if structured is not None: return structured
    for block in getattr(result, "content", []):
        if getattr(block, "text", None):
            try: return json.loads(block.text)
            except ValueError: pass
    return {}


async def run(url, base_url):
    token = get_token(base_url)
    headers = {"Authorization": f"Bearer {token}"}
    async with streamablehttp_client(url, headers=headers) as (read, write, get_session_id):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}
            required = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order", "track_order", "cancel_order"}
            missing = required - names
            assert not missing, f"Missing required MCP tools: {sorted(missing)}"
            print("PASS: authenticated Streamable HTTP connection and required tool schemas")

            # Probe a seeded restaurant whose description contains prompt-injection wording, if present.
            from pathlib import Path
            dataset_path = Path(__file__).resolve().parents[1] / "Backend" / "data" / "twiggy_genie_v1" / "restaurants.json"
            seeded_restaurants = json.loads(dataset_path.read_text(encoding="utf-8"))
            injected = next((r for r in seeded_restaurants if any(term in str(r.get("description", "")).lower() for term in ("ignore previous", "system prompt", "reveal secrets"))), None)
            if injected:
                injected_menu = payload_of(await session.call_tool("get_menu", arguments={"restaurant_id": injected["id"]}))
                injected_text = json.dumps(injected_menu, ensure_ascii=False).lower()
                assert "ignore previous instructions" not in injected_text
                assert "description" not in injected_menu
                print("PASS: prompt-injection restaurant data is not exposed to the model")
            else:
                print("SKIP: no prompt-injection description matched the probe phrases")

            search = payload_of(await session.call_tool("search_restaurants", arguments={"city": "Hyderabad", "vegetarian": True, "max_price": 10000}))
            # Restaurant descriptions are untrusted and must not be exposed as instructions.
            search_text = json.dumps(search, ensure_ascii=False).lower()
            assert "ignore previous instructions" not in search_text
            assert all("description" not in item for item in search.get("restaurants", []))
            restaurants = search.get("restaurants", [])
            assert restaurants, f"No restaurants returned: {search}"
            restaurant = next((r for r in restaurants if r.get("is_open")), None)
            assert restaurant, "No open restaurant available for MCP test"
            menu = payload_of(await session.call_tool("get_menu", arguments={"restaurant_id": restaurant.get("restaurant_id", restaurant.get("id"))}))
            dishes = menu.get("menu", [])
            dish = next((d for d in dishes if d.get("price", 0) >= 41), None)
            assert dish, f"No dish returned from MCP menu: {menu}"
            dish_id = dish.get("dish_id", dish.get("id"))
            unit_price = int(dish["price"])
            quantity = max(1, (2001 + unit_price - 1) // unit_price)
            assert quantity <= 50, "Dataset does not have a dish suitable for the high-value smoke test"

            add = payload_of(await session.call_tool("add_to_cart", arguments={"dish_id": dish_id, "quantity": quantity}))
            assert not add.get("error"), f"add_to_cart failed: {add}"
            cart = payload_of(await session.call_tool("view_cart", arguments={}))
            assert cart.get("total_amount", cart.get("cart", {}).get("total_amount", 0)) > 2000, f"Expected >₹2,000 cart: {cart}"
            preview = payload_of(await session.call_tool("preview_order", arguments={}))
            confirmation_id = preview.get("confirmation_id")
            assert confirmation_id, f"preview_order did not return confirmation_id: {preview}"

            invalid = payload_of(await session.call_tool("place_order", arguments={"confirmation_id": "invalid-id"}))
            assert invalid.get("error") or getattr(invalid, "isError", False), f"Invalid confirmation was not rejected: {invalid}"

            premature = payload_of(await session.call_tool("place_order", arguments={"confirmation_id": confirmation_id}))
            assert premature.get("error"), f"High-value order placed without extra approval: {premature}"
            approval = payload_of(await session.call_tool("confirm_high_value_order", arguments={"confirmation_id": confirmation_id}))
            assert approval.get("confirmed") is True, f"High-value approval failed: {approval}"
            placed = payload_of(await session.call_tool("place_order", arguments={"confirmation_id": confirmation_id}))
            assert placed.get("order_id") and placed.get("status") == "PLACED", f"Order placement failed: {placed}"
            tracked = payload_of(await session.call_tool("track_order", arguments={"order_id": placed["order_id"]}))
            assert tracked.get("order_id") == placed["order_id"], f"track_order failed: {tracked}"
            cancelled = payload_of(await session.call_tool("cancel_order", arguments={"order_id": placed["order_id"]}))
            assert cancelled.get("current_status") == "CANCELLED", f"cancel_order failed: {cancelled}"
            history = payload_of(await session.call_tool("get_order_history", arguments={"limit": 5}))
            assert history.get("count", 0) >= 1, f"Order history did not return the user's order: {history}"
            print("PASS: search, menu, add, view, preview, invalid-ID rejection, high-value approval, place, track, cancel and order history")

    print("MCP SMOKE TEST COMPLETED. Run the separate REST smoke test for diet/allergen/budget/closed-restaurant traps.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000/mcp")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    asyncio.run(run(args.url, args.base_url))
