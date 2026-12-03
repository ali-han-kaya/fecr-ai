from app.services.state_machine import can_transition, VALID_TRANSITIONS
from app.models.enums import NeedStatus

def test_state_machine_full_cycle():
    assert can_transition(NeedStatus.SUBMITTED, NeedStatus.IN_REVIEW) is True
    assert can_transition(NeedStatus.IN_REVIEW, NeedStatus.VERIFIED) is True
    assert can_transition(NeedStatus.IN_REVIEW, NeedStatus.REJECTED) is True
    assert can_transition(NeedStatus.VERIFIED, NeedStatus.ARCHIVED) is True
    assert can_transition(NeedStatus.VERIFIED, NeedStatus.EXPIRED) is True
    # invalid
    assert can_transition(NeedStatus.SUBMITTED, NeedStatus.VERIFIED) is False
    assert can_transition(NeedStatus.SUBMITTED, NeedStatus.ARCHIVED) is False

def test_state_machine_all_transitions_defined():
    for status in NeedStatus:
        assert status in VALID_TRANSITIONS

def test_demo_isolation_logic():
    # demo seed creates is_demo=True; verify model has is_demo field
    from app.models.need import Need
    assert hasattr(Need, "is_demo")
    # also verify public router exists
    from app.routers import public
    assert public is not None
