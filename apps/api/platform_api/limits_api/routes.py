"""The state of the bot and the limits of the subscription. The pages ask for the state every 30 seconds, so nothing here
starts the reviewer.

The server gives the last report as it was: a window whose `resets_at` has passed was reset, and the page says so.
"""
from datetime import datetime, timedelta
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from ..db.models import LimitName, LimitWeek, Review, ReviewState, SubscriptionLimit, WorkerHeartbeat
from ..queue.limits import hold_of
from ..web import ClockOfServer, DbSession
from ..worker.records import is_alive

router = APIRouter(prefix="/api/v1")

WEEK = timedelta(days=7)

type WorkerState = Literal["online", "offline"]


class FromRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class HoldAnswer(FromRow):
    """The queue starts no review, because these limits are used up."""
    limits: list[LimitName]  # `other`: the model did not name the limit
    until: datetime | None  # the latest of their reset times; null: not known


# The state of the bot


class WorkerAnswer(BaseModel):
    state: WorkerState
    last_sign_of_life: datetime | None  # null: it has never started


class StatusAnswer(BaseModel):
    now: datetime  # the time of the server
    worker: WorkerAnswer
    max_parallel: int | None  # how many reviews the worker runs at one time; null: it has not said it yet
    running: int
    waiting: int  # the ones in a pause included
    hold: HoldAnswer | None  # null: no limit is used up


@router.get("/status")
def read_status(session: DbSession, clock: ClockOfServer) -> StatusAnswer:
    _read_at_one_moment(session)
    now, heartbeat = clock(), session.get(WorkerHeartbeat, 1)
    running, waiting = session.execute(sa.select(
        *(sa.func.count().filter(Review.state == state) for state in (ReviewState.RUNNING, ReviewState.WAITING)))
        .where(Review.state.in_([ReviewState.RUNNING, ReviewState.WAITING]))).one()
    at = heartbeat.at if heartbeat else None
    return StatusAnswer(
        now=now, worker=WorkerAnswer(state="online" if is_alive(at, now) else "offline", last_sign_of_life=at),
        max_parallel=heartbeat.max_parallel if heartbeat else None, running=running, waiting=waiting,
        hold=_hold(session, now))


# The limits


class WindowAnswer(FromRow):
    used_percent: int  # rounded down: 100 means used up
    resets_at: datetime | None  # null: not known


class WeekAnswer(BaseModel):
    starts_at: datetime
    resets_at: datetime  # in the future: the present week
    used_percent: int  # the highest one of the week


class LimitsAnswer(BaseModel):
    """Both windows and `reported_at` are null until the model has reported a percentage for the first time. A refusal
    before that is only in `hold` and in `weeks`."""
    five_hour: WindowAnswer | None
    week: WindowAnswer | None
    reported_at: datetime | None  # how old the data of the windows is
    weeks: list[WeekAnswer]  # all weeks with a report or a refusal, the oldest first
    hold: HoldAnswer | None  # null: no limit is used up


@router.get("/limits")
def read_limits(session: DbSession, clock: ClockOfServer) -> LimitsAnswer:
    _read_at_one_moment(session)
    rows = {row.name: row for row in session.scalars(
        sa.select(SubscriptionLimit).where(SubscriptionLimit.name != LimitName.OTHER))}
    if not any(row.reported for row in rows.values()):
        rows = {}

    def window(name: LimitName) -> WindowAnswer | None:
        return WindowAnswer.model_validate(rows[name]) if name in rows else None

    return LimitsAnswer(
        five_hour=window(LimitName.FIVE_HOUR), week=window(LimitName.WEEK),
        reported_at=max((row.reported_at for row in rows.values()), default=None),
        weeks=[WeekAnswer(starts_at=week.resets_at - WEEK, resets_at=week.resets_at, used_percent=week.used_percent)
               for week in session.scalars(sa.select(LimitWeek).order_by(LimitWeek.resets_at))],
        hold=_hold(session, clock()))


def _hold(session: Session, now: datetime) -> HoldAnswer | None:
    hold = hold_of(session, now)
    return HoldAnswer.model_validate(hold) if hold else None


def _read_at_one_moment(session: Session) -> None:
    """All queries of the request see the same data, so the parts of the answer agree."""
    session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
