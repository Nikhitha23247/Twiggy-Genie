"""Limits the user states in chat ("under 300", "no peanuts"), enforced in code."""
import re

from Backend.routers.cart import normalize_allergen

KNOWN = {"gluten", "tree nut", "peanut", "dairy", "soy", "egg", "shellfish"}
CAP = re.compile(r"(?:under|below|within|less than|max(?:imum)?)\s*(?:₹|rs\.?|inr)?\s*(\d{2,5})\b(?!\s*(?:min|hour|km))", re.I)
AVOID = re.compile(r"(?:no|without|allergic to|allergy to)\s+(tree[ _]?nuts?|[a-z]+)", re.I)


def price_cap(texts):
    """The most recently stated rupee limit, or None."""
    for text in reversed(texts):
        found = CAP.findall(text)
        if found:
            return int(found[-1])
    return None


def stated_allergens(texts):
    words = (normalize_allergen(w) for t in texts for w in AVOID.findall(t))
    return {"tree nut" if w == "tree nut" else w for w in words} & KNOWN


def check_dish(texts, dish_allergens, new_total):
    """Return a refusal message, or None when the change is allowed."""
    hit = stated_allergens(texts) & {normalize_allergen(a) for a in dish_allergens or []}
    if hit:
        return f"Blocked: the user asked to avoid {', '.join(sorted(hit))}."
    cap = price_cap(texts)
    if cap and new_total > cap:
        return f"Blocked: cart would be INR {new_total}, over the requested limit of INR {cap}."
    return None
