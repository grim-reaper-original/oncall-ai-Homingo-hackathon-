from datetime import datetime, timezone


def now() -> datetime:
    return datetime.now(timezone.utc)


def is_expired(token: dict) -> bool:
    return token["expires_at"] < now()
