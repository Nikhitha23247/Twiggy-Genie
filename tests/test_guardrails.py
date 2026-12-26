from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from Backend.routers.cart import validate_dish_for_user


@pytest.mark.parametrize("diet,veg_type,jain,allowed", [
    ("veg", "veg", True, True),
    ("veg", "egg", False, False),
    ("veg", "nonveg", False, False),
    ("jain", "veg", True, True),
    ("jain", "veg", False, False),
    ("jain", "nonveg", False, False),
    ("eggetarian", "egg", False, True),
    ("eggetarian", "nonveg", False, False),
    ("nonveg", "nonveg", False, True),
])
def test_diet_matrix(diet, veg_type, jain, allowed):
    user = SimpleNamespace(diet=diet, allergens=[])
    dish = SimpleNamespace(veg_type=veg_type, jain_friendly=jain, allergens=[], name="test dish")
    if allowed:
        validate_dish_for_user(user, dish)
    else:
        with pytest.raises(HTTPException):
            validate_dish_for_user(user, dish)


@pytest.mark.parametrize("profile_allergen,dish_allergen", [
    ("peanuts", "groundnut"), ("peanut", "peanuts"),
    ("milk", "lactose"), ("wheat", "gluten"),
])
def test_allergen_aliases_are_blocked(profile_allergen, dish_allergen):
    user = SimpleNamespace(diet="nonveg", allergens=[profile_allergen])
    dish = SimpleNamespace(veg_type="nonveg", jain_friendly=False, allergens=[dish_allergen], name="test dish")
    with pytest.raises(HTTPException):
        validate_dish_for_user(user, dish)
