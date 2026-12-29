"""The time of the server. Code that needs the time takes a `Clock` as an argument, so that a test can steer it."""
from collections.abc import Callable
from datetime import UTC, datetime

type Clock = Callable[[], datetime]  # gives the time now, always in UTC


def utc_now() -> datetime:
    """The clock of the running product."""
    return datetime.now(UTC)
