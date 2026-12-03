from app.services.state_machine import can_transition, VALID_TRANSITIONS

def test_verified_not_directly_writable():
    assert not can_transition("SUBMITTED", "VERIFIED")
    assert can_transition("SUBMITTED", "IN_REVIEW")
    assert can_transition("IN_REVIEW", "VERIFIED")
    assert can_transition("IN_REVIEW", "REJECTED")

def test_state_machine_deterministic():
    assert VALID_TRANSITIONS["VERIFIED"] == ["ARCHIVED", "EXPIRED"]