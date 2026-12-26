"""Deterministic checkout confirmation parsing and state transitions."""
import re


def normalize_confirmation(message: str) -> str:
    """Normalize punctuation/whitespace while preserving the actual words."""
    normalized = re.sub(r"[^a-z0-9]+", " ", (message or "").lower())
    return " ".join(normalized.split())


def is_explicit_confirmation(message: str) -> bool:
    """Accept clear confirmations, but reject conditional or mixed requests."""
    normalized = normalize_confirmation(message)
    accepted = {
        "yes", "yes please", "yeah", "yeah please", "yep", "yep please",
        "sure", "sure please", "ok", "okay", "go ahead", "go ahead please",
        "confirm", "confirm please", "confirm it", "confirm the order",
        "confirm my order", "i confirm", "i confirm it", "i confirm the order",
        "i confirm my order", "yes confirm", "yes confirm it",
        "yes confirm the order", "yes confirm my order", "yes i confirm",
        "yes i confirm it", "yes i confirm the order", "yes i confirm my order",
        "yes place it", "yes place the order", "yes place my order",
        "place it", "place the order", "place my order",
        "please place it", "please place the order", "please place my order",
        "yes please place it", "yes please place the order",
        "yes i confirm place the order", "yes i confirm and place the order",
        "yes confirm and place the order", "i confirm place the order",
        "yes i confirm place it", "yes i confirm and place it",
        "yes go ahead and place the order", "go ahead and place the order",
        # Hinglish
        "haan", "ha", "haan ji", "haan kar do", "haan order kar do", "order kar do",
        "confirm karo", "confirm kar do", "theek hai order karo",
    }
    return normalized in accepted


def checkout_decision(pending, message: str, limit: float = 2000):
    """Return a deterministic checkout decision for an existing preview.

    Regular orders: one confirmation -> place.
    High-value orders: first confirmation -> ask again; second confirmation
    -> record high-value approval and place using the same confirmation ID.
    """
    if not pending:
        return {"action": "none"}
    if not is_explicit_confirmation(message):
        return {"action": "none"}

    high_value = float(pending.get("total", 0)) > min(2000, limit)
    if high_value and not pending.get("first_yes"):
        return {"action": "ask_second_confirmation"}

    return {
        "action": "place",
        "confirmation_id": pending["id"],
        "high_value": high_value,
        "tools": (["confirm_high_value_order", "place_order"] if high_value else ["place_order"]),
    }


def order_gate(pending, fresh, message, limit: float = 2000):
    """Return placement arguments only after an explicit post-preview confirmation."""
    if not pending or fresh:
        return None, "Show the preview and wait for the user to reply."
    if not is_explicit_confirmation(message):
        return None, "The user has not explicitly confirmed. Ask them to reply 'confirm'."
    high = pending["total"] > min(2000, limit)
    if high and not pending["first_yes"]:
        pending["first_yes"] = True
        return None, (
            f"Order total is INR {pending['total']}, above INR 2000 or your budget. "
            "Ask the user to reply 'confirm' a second time."
        )
    return {
        "confirmation_id": pending["id"],
        "high_value_confirmed": high,
    }, None
