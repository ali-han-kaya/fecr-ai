from app.utils.pii import contains_pii

def test_pii_email():
    ok, pat = contains_pii("ahmet@example.com")
    assert ok is True
    # pattern contains @ or is email regex
    assert pat is not None and "@" in pat or "A-Za-z" in pat

def test_pii_phone():
    ok, pat = contains_pii("+491761234567")
    assert ok is True

def test_pii_name_simple():
    ok, pat = contains_pii("Ahmet Yilmaz")
    assert ok is True

def test_pii_titled():
    ok, pat = contains_pii("Herr Ahmet Yilmaz")
    assert ok is True

def test_pii_allowlist_ber():
    ok, pat = contains_pii("BER-2024-001")
    assert ok is False

def test_pii_allowlist_tafel():
    ok, pat = contains_pii("TAFEL-12345")
    assert ok is False

def test_pii_clean_ref():
    ok, pat = contains_pii("REQ-abc-123")
    assert ok is False

def test_pii_clean_simple():
    ok, pat = contains_pii("ref-123")
    assert ok is False
