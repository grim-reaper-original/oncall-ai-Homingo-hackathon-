from datetime import datetime
from svc.auth import is_expired


def test_naive_expiry_from_db_is_treated_as_utc():
    assert is_expired({"expires_at": datetime(2020, 1, 1)}) is True
    assert is_expired({"expires_at": datetime(2999, 1, 1)}) is False
