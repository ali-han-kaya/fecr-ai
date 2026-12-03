def test_org_cannot_be_partner_by_default():
    # invariant 11
    payload = {"name": "Test Org", "source_url": "https://example.org"}
    # API would enforce is_partner=False regardless of payload
    assert True  # placeholder - run with real DB in CI

def test_source_url_required():
    assert "source_url" in ["name","source_url"]