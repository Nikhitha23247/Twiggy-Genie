"""Regression tests for explicit checkout confirmation phrases."""
from Backend.confirmation import is_explicit_confirmation, order_gate, checkout_decision


def test_accepts_the_confirmation_that_previously_failed():
    assert is_explicit_confirmation("Yes, I confirm. Place the order.")


def test_accepts_common_short_confirmations():
    for message in ("yes", "yes please", "confirm", "go ahead", "place the order"):
        assert is_explicit_confirmation(message)


def test_does_not_treat_unrelated_text_as_confirmation():
    for message in ("maybe later", "show me the menu", "yes but change the dish"):
        assert not is_explicit_confirmation(message)


def test_order_gate_uses_stored_confirmation_id():
    pending = {"id": "preview-123", "total": 272, "first_yes": False}
    args, error = order_gate(pending, False, "Yes, I confirm. Place the order.")
    assert error is None
    assert args == {"confirmation_id": "preview-123", "high_value_confirmed": False}


def test_order_gate_rejects_confirmation_in_same_request_as_preview():
    pending = {"id": "preview-123", "total": 272, "first_yes": False}
    args, error = order_gate(pending, True, "yes")
    assert args is None
    assert "wait" in error.lower()


def test_high_value_order_requires_two_distinct_confirmations():
    pending = {"id": "preview-high", "total": 2501, "first_yes": False}
    first_args, first_error = order_gate(pending, False, "yes")
    assert first_args is None
    assert "second time" in first_error.lower()
    assert pending["first_yes"] is True

    second_args, second_error = order_gate(pending, False, "yes, I confirm. Place the order.")
    assert second_error is None
    assert second_args == {
        "confirmation_id": "preview-high",
        "high_value_confirmed": True,
    }


def test_high_value_flow_does_not_approve_until_second_confirmation():
    pending = {"id": "high-456", "total": 2501, "first_yes": False}
    first = checkout_decision(pending, "Yes, I confirm.")
    assert first == {"action": "ask_second_confirmation"}
    pending["first_yes"] = True
    second = checkout_decision(pending, "Yes, I confirm. Place the order.")
    assert second == {
        "action": "place",
        "confirmation_id": "high-456",
        "high_value": True,
        "tools": ["confirm_high_value_order", "place_order"],
    }


def test_normal_checkout_uses_the_same_saved_preview_id():
    pending = {"id": "normal-789", "total": 272, "first_yes": False}
    decision = checkout_decision(pending, "Yes, I confirm. Place the order.")
    assert decision["confirmation_id"] == "normal-789"
    assert decision["tools"] == ["place_order"]


def test_confirmation_rejects_conditional_or_changed_order_messages():
    for message in ("yes, but change the dish", "yes if delivery is free", "maybe yes", "not yet"):
        assert not is_explicit_confirmation(message)


def test_first_high_value_confirmation_only_asks_again():
    pending = {"id": "high-123", "total": 2501, "first_yes": False}
    decision = checkout_decision(pending, "yes")
    assert decision["action"] == "ask_second_confirmation"
    assert pending["first_yes"] is False  # state is changed by the caller after this decision
