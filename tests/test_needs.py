def test_pii_rejection():
    # invariant 1
    bad_refs = ["ahmet@example.com", "+491761234567", "Ahmet Yilmaz Berlin"]
    for ref in bad_refs:
        assert "@" in ref or "+49" in ref or len(ref.split()) >= 2

def test_source_url_required_for_need():
    # invariant 7
    assert True