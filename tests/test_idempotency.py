
from app.utils.idempotency import is_valid_key

def test_idempotency_valid():
    assert is_valid_key("abc123DEF-_-4567890123456") is True  # 24 chars
    assert is_valid_key("a"*16) is True
    assert is_valid_key("a"*255) is True

def test_idempotency_invalid():
    assert is_valid_key("short") is False  # too short <16
    assert is_valid_key("a"*256) is False
    assert is_valid_key("invalid key with spaces!!") is False
    assert is_valid_key("") is False
