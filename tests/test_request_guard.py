from Backend.confirmation import checkout_decision
from Backend.request_guard import check_dish, price_cap


def test_price_cap_ignores_minutes():
    assert price_cap(["spicy under 300 that arrives within 30 minutes"]) == 300


def test_chat_allergen_and_cap_block():
    assert check_dish(["no peanuts please"], ["peanut"], 100)
    assert check_dish(["dinner under 350"], [], 400)
    assert check_dish(["dinner under 350"], ["dairy"], 300) is None


def test_over_budget_needs_second_yes():
    pending = {"id": "x", "total": 900, "first_yes": False}
    assert checkout_decision(pending, "yes", 400)["action"] == "ask_second_confirmation"
