"""Fast unit checks for core safety helpers."""
from types import SimpleNamespace

from Backend.routers.cart import normalize_allergen, validate_dish_for_user
from Backend.routers.restaurants import calculate_distance, calculate_eta
from Backend.routers.orders import ORDER_STATUSES, advance_order_by_elapsed_time
from fastapi import HTTPException
from datetime import datetime, timedelta, timezone


def test_allergen_aliases_normalize_to_same_value():
    assert normalize_allergen("peanuts") == normalize_allergen("groundnut") == "peanut"
    assert normalize_allergen("milk") == normalize_allergen("lactose") == "dairy"


def test_vegetarian_guardrail_rejects_meat():
    user = SimpleNamespace(diet="veg", allergens=[])
    dish = SimpleNamespace(veg_type="nonveg", allergens=[], name="Chicken curry")
    try:
        validate_dish_for_user(user, dish)
    except HTTPException as exc:
        assert exc.status_code == 400
    else:
        raise AssertionError("Non-vegetarian dish was accepted for a vegetarian user")


def test_peanut_guardrail_rejects_groundnut_alias():
    user = SimpleNamespace(diet="nonveg", allergens=["peanuts"])
    dish = SimpleNamespace(veg_type="nonveg", allergens=["groundnut"], name="Satay")
    try:
        validate_dish_for_user(user, dish)
    except HTTPException as exc:
        assert exc.status_code == 400
    else:
        raise AssertionError("Groundnut allergen was not blocked")


def test_distance_and_city_eta_are_positive():
    distance = calculate_distance(17.385, 78.4867, 17.4, 78.5)
    assert distance > 0
    restaurant = SimpleNamespace(lat=17.4, lng=78.5)
    eta = calculate_eta(restaurant, 12, None, None, city="Hyderabad")
    assert eta and eta[0] >= 12 and eta[1] > 0


def test_order_lifecycle_advances_from_elapsed_time():
    order = SimpleNamespace(status="PLACED", placed_at=datetime.now(timezone.utc)-timedelta(seconds=30), status_updated_at=None)
    class DB:
        def commit(self): pass
    advance_order_by_elapsed_time(order, DB())
    assert order.status == "PREPARING"
    assert ORDER_STATUSES == ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
