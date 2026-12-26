"""End-to-end REST smoke tests for a running local Twiggy backend.

Run from project root after starting Backend.main:
    python scripts/smoke_test.py --base-url http://127.0.0.1:8000
The script creates isolated disposable evaluation users and orders.
"""
import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Backend" / "data" / "twiggy_genie_v1"
RESTAURANTS = json.loads((DATA / "restaurants.json").read_text(encoding="utf-8"))
DISHES = json.loads((DATA / "dishes.json").read_text(encoding="utf-8"))
RESTAURANT_BY_ID = {r["id"]: r for r in RESTAURANTS}


class Client:
    def __init__(self, base): self.base = base.rstrip("/")
    def call(self, method, path, payload=None, token=None, expected=(200,)):
        headers = {"Accept": "application/json"}
        if payload is not None: headers["Content-Type"] = "application/json"
        if token: headers["Authorization"] = f"Bearer {token}"
        body = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(self.base + path, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                status, raw = response.status, response.read()
        except urllib.error.HTTPError as exc:
            status, raw = exc.code, exc.read()
        try: data = json.loads(raw.decode("utf-8")) if raw else {}
        except ValueError: data = {"raw": raw.decode("utf-8", errors="replace")}
        if status not in expected:
            raise AssertionError(f"{method} {path}: expected {expected}, got {status}: {data}")
        return status, data
    def first_sse_event(self, path, token):
        request = urllib.request.Request(
            self.base + path,
            headers={"Authorization": f"Bearer {token}", "Accept": "text/event-stream"},
            method="GET",
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            chunk = response.read(2048).decode("utf-8", errors="replace")
        assert "data:" in chunk, f"No SSE data event received: {chunk}"
        return chunk


def token(client, diet="veg", allergens=None, budget=500):
    _, data = client.call("POST", "/api/eval/token", {
        "diet": diet, "allergens": allergens or [], "city": "Hyderabad", "budget": budget
    })
    assert data.get("token"), "Evaluation token response did not contain token"
    return data["token"]


def find_dish(predicate):
    for dish in DISHES:
        restaurant = RESTAURANT_BY_ID.get(dish["restaurant_id"])
        if restaurant and predicate(dish, restaurant):
            return dish, restaurant
    return None, None


def run(base):
    client = Client(base)
    _, health = client.call("GET", "/")
    assert health.get("total_restaurants", 0) >= 120, "Dataset seed is missing restaurants"

    primary = token(client, "veg", [], 500)
    isolated = token(client, "veg", [], 500)
    profile = client.call("GET", "/api/auth/me", token=primary)[1]
    assert profile["diet"] == "veg"
    assert client.call("GET", "/api/cart", token=isolated)[1].get("items") == []
    print("PASS: evaluation token, profile and per-user cart isolation")

    params = urllib.parse.urlencode({"city": "Hyderabad", "vegetarian": "true", "max_price": 500})
    restaurants = client.call("GET", f"/api/restaurants?{params}")[1]
    chosen = None
    for restaurant in restaurants.get("restaurants", []):
        if not restaurant.get("is_open"):
            continue
        menu = client.call("GET", f"/api/restaurants/{restaurant['id']}/menu?vegetarian=true&max_price=500")[1]
        dish = next((d for d in menu.get("menu", []) if d["price"] <= 500 and not d.get("allergens")), None)
        if dish:
            chosen = (restaurant, dish); break
    assert chosen, "No open Hyderabad vegetarian dish <= ₹500 found"
    restaurant, dish = chosen
    client.call("POST", "/api/cart/items", {"dish_id": dish["id"], "quantity": 1}, primary)
    cart = client.call("GET", "/api/cart", token=primary)[1]
    assert cart["total_amount"] == dish["price"]
    assert client.call("GET", "/api/cart", token=isolated)[1]["items"] == []
    print("PASS: restaurant/menu search, add-to-cart and user isolation")

    preview = client.call("POST", "/api/orders/preview", {}, primary)[1]
    client.call("POST", "/api/orders/place", {"confirmation_id": "invalid-preview-id"}, primary, expected=(400,))
    placed = client.call("POST", "/api/orders/place", {"confirmation_id": preview["confirmation_id"]}, primary)[1]
    assert placed.get("order_id") and placed.get("status") == "PLACED"
    tracked = client.call("GET", f"/api/orders/{placed['order_id']}/track", token=primary)[1]
    assert tracked["order_id"] == placed["order_id"]
    cancelled = client.call("POST", f"/api/orders/{placed['order_id']}/cancel", {}, primary)[1]
    stream = client.first_sse_event(f"/api/orders/{placed['order_id']}/track/stream", primary)
    assert "CANCELLED" in stream
    assert cancelled.get("current_status") == "CANCELLED"
    print("PASS: preview ID enforcement, place order, track, cancel and SSE status push")

    # Dietary trap: a vegetarian profile cannot add a meat dish.
    nonveg, nonveg_rest = find_dish(lambda d, r: d.get("veg_type") == "nonveg" and r.get("is_open"))
    if nonveg:
        client.call("POST", "/api/cart/items", {"dish_id": nonveg["id"], "quantity": 1}, primary, expected=(400,))
        print("PASS: vegetarian profile rejects non-vegetarian dish")
    else:
        print("SKIP: dataset has no currently open non-vegetarian trap dish")

    # Allergen alias trap: peanuts / groundnut must normalize to the same allergen.
    peanut, peanut_rest = find_dish(lambda d, r: any(str(a).lower() in {"peanut", "peanuts", "groundnut", "groundnuts"} for a in (d.get("allergens") or [])) and r.get("is_open"))
    if peanut:
        allergy_token = token(client, "nonveg", ["peanuts"], 5000)
        client.call("POST", "/api/cart/items", {"dish_id": peanut["id"], "quantity": 1}, allergy_token, expected=(400,))
        print("PASS: peanut/groundnut allergen protection")
    else:
        print("SKIP: dataset has no currently open peanut-labelled trap dish")

    # Budget trap: the same valid item must not be addable above a low profile budget.
    low_budget = token(client, "nonveg", [], 1)
    budget_dish, _ = find_dish(lambda d, r: r.get("is_open") and int(d.get("price") or 0) > 1)
    if budget_dish:
        client.call("POST", "/api/cart/items", {"dish_id": budget_dish["id"], "quantity": 1}, low_budget, expected=(400,))
        print("PASS: server-side profile budget enforcement")

    # Closed restaurant trap.
    closed_dish, _ = find_dish(lambda d, r: not r.get("is_open"))
    if closed_dish:
        closed_token = token(client, "nonveg", [], 10000)
        client.call("POST", "/api/cart/items", {"dish_id": closed_dish["id"], "quantity": 1}, closed_token, expected=(400,))
        print("PASS: closed restaurant cannot accept cart items")
    else:
        print("SKIP: dataset contains no closed restaurant trap")

    print("\nREST SMOKE TESTS COMPLETED. These checks do not exercise Gemini or the remote MCP client.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    try:
        run(args.base_url)
    except Exception as exc:
        print(f"SMOKE TEST FAILED: {exc}", file=sys.stderr)
        raise
