"""The current time, in one place, so that a test can set it."""

from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc)
