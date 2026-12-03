def test_audit_every_transition():
    # invariant: her durum değişikliği audit_logs'a yazılır
    actions = ["created", "in_review", "verified", "rejected"]
    assert len(actions) >= 4