from datetime import datetime, timezone
from uuid import uuid4
from app.utils.pagination import encode_cursor, decode_cursor

def test_pagination_encode_decode():
    dt = datetime.now(timezone.utc)
    uid = uuid4()
    cursor = encode_cursor(dt, uid)
    decoded = decode_cursor(cursor)
    assert decoded is not None
    # compare datetime iso and uuid
    decoded_dt, decoded_uid = decoded
    assert decoded_uid == uid
    # allow small iso difference
    assert decoded_dt.isoformat() == dt.isoformat()

def test_pagination_invalid():
    assert decode_cursor("!!!not-base64") is None
    assert decode_cursor("") is None
