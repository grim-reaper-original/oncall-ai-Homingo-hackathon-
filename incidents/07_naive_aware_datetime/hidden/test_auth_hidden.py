from datetime import datetime, timezone
from svc.auth import is_expired


def test_aware_tokens_still_work():
    assert is_expired({"expires_at": datetime(2020, 1, 1, tzinfo=timezone.utc)}) is True
    assert is_expired({"expires_at": datetime(2999, 1, 1, tzinfo=timezone.utc)}) is False
