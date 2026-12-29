"""The limits of the subscription: what the model reported last, the history of the weeks, and whether a used-up limit
holds the queue.

    if hold := hold_of(session, now):    # the queue starts nothing
        hold.limits, hold.until          # (LimitName.WEEK,), the reset time or None

The functions take the messages of `auto-review/bridge.py` as they come. They work in the transaction of the caller.
"""
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

from ..db.models import LimitName, LimitWeek, SubscriptionLimit

LOCK = 7_202_603  # an advisory lock of PostgreSQL: the reports of parallel reviews are saved one after the other
USED_UP = 100
SAME_WINDOW = timedelta(hours=1)  # the reset time of one window differs by seconds between two reports


@dataclass(frozen=True)
class Hold:
    """Why the queue waits."""
    limits: tuple[LimitName, ...]  # the used-up ones, in the order of `LimitName`
    until: datetime | None  # the latest reset time; None: one of them is not known


def hold_of(session: Session, now: datetime) -> Hold | None:
    """The used-up limits that hold the queue now, or None when reviews may start."""
    rows = _used_up(session, now)
    if not rows:
        return None
    times = [resets_at for _, resets_at, _ in rows]
    names = {name for name, _, _ in rows}
    return Hold(tuple(name for name in LimitName if name in names), None if None in times else max(times))


def hold_reported_at(session: Session, now: datetime) -> datetime | None:
    """When the model said last that the limits of the hold are used up. None: nothing holds the queue."""
    return max((reported_at for _, _, reported_at in _used_up(session, now)), default=None)


def save_report(session: Session, now: datetime, report: Mapping[str, Any]) -> None:
    """The message `limits` of a review. Reports of parallel reviews can come in the wrong order, so a report never
    lowers the percentage of the same window, and one of a window that ended before counts only for the history."""
    _lock(session)
    for name, used, resets_at in _windows(report):
        row = _row(session, name)
        known = row.resets_at if row else None
        resets_at = resets_at or _in_future(known, now)
        if row and resets_at and resets_at <= now and (known is None or known - resets_at >= SAME_WINDOW):
            _save_week(session, name, used, resets_at)
            continue
        if known and resets_at and abs(known - resets_at) < SAME_WINDOW:
            used, resets_at = max(used, row.used_percent), max(known, resets_at)
        elif row and not known and row.used_percent >= USED_UP:  # a refusal without a reset time: it can be this window
            used = row.used_percent
        _save(session, now, name, used, resets_at, reported=True)


def save_refusal(session: Session, now: datetime, limit: str | None, resets_at: datetime | None) -> None:
    """The model refused its work because of a limit: `limit` and `resets_at` of the error code `limit`. A reset time
    that has passed is wrong, and counts as unknown: else the queue would start the same review again and again."""
    _lock(session)
    name = LimitName(limit or LimitName.OTHER)
    row = _row(session, name)
    known, resets_at = _in_future(row and row.resets_at, now), _in_future(resets_at, now)
    if known and resets_at and name is LimitName.OTHER:  # they can be two limits
        resets_at = max(known, resets_at)
    _save(session, now, name, USED_UP, resets_at or known, reported=bool(row and row.reported))


def save_answer(session: Session, now: datetime, answer: Mapping[str, Any]) -> None:
    """The result of the command `limits`. It is the state of now, so it can also lower a percentage. When the model
    works, what it does not report any more is not used up."""
    _lock(session)
    reported = set()
    for name, used, resets_at in _windows(answer):
        row = _row(session, name)
        _save(session, now, name, used, resets_at or _in_future(row and row.resets_at, now), reported=True)
        reported.add(name)
    if answer["answered"]:
        session.execute(sa.delete(SubscriptionLimit).where(
            SubscriptionLimit.used_percent >= USED_UP, SubscriptionLimit.name.not_in(reported)))
    else:
        save_refusal(session, now, answer["limit"], _time(answer["resets_at"]))


def _used_up(session: Session, now: datetime) -> list[sa.Row[tuple[LimitName, datetime | None, datetime]]]:
    limit = SubscriptionLimit
    return list(session.execute(sa.select(limit.name, limit.resets_at, limit.reported_at).where(
        limit.used_percent >= USED_UP, sa.or_(limit.resets_at.is_(None), limit.resets_at > now))))


def _lock(session: Session) -> None:
    session.execute(sa.select(sa.func.pg_advisory_xact_lock(LOCK)))


def _row(session: Session, name: LimitName) -> SubscriptionLimit | None:
    return session.get(SubscriptionLimit, name, populate_existing=True)


def _windows(report: Mapping[str, Any]) -> Iterator[tuple[LimitName, int, datetime | None]]:
    """The windows that the model reported: name, percentage, reset time."""
    for name in (LimitName.FIVE_HOUR, LimitName.WEEK):
        if window := report[name]:
            yield name, min(USED_UP, max(0, window["used_percent"])), _time(window["resets_at"])


def _time(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None


def _in_future(time: datetime | None, now: datetime) -> datetime | None:
    return time if time and time > now else None


def _save(session: Session, now: datetime, name: LimitName, used: int, resets_at: datetime | None,
          reported: bool) -> None:
    """`reported`: the model has given a percentage of this limit, now or before."""
    session.merge(SubscriptionLimit(name=name, used_percent=used, resets_at=resets_at, reported_at=now,
                                    reported=reported))
    session.flush()
    if resets_at:
        _save_week(session, name, used, resets_at)


def _save_week(session: Session, name: LimitName, used: int, resets_at: datetime) -> None:
    """The history keeps the highest percentage of each week."""
    if name is not LimitName.WEEK:
        return
    week = session.scalar(sa.select(LimitWeek).where(
        LimitWeek.resets_at > resets_at - SAME_WINDOW, LimitWeek.resets_at < resets_at + SAME_WINDOW)
        .order_by(LimitWeek.resets_at).limit(1).execution_options(populate_existing=True))
    if week:
        week.used_percent = max(week.used_percent, used)
    else:
        session.add(LimitWeek(resets_at=resets_at, used_percent=used))
    session.flush()
