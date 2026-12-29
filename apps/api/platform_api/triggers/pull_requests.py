"""Fetches pull requests with `bridge.py select` and saves them.

While GitHub answers, another process can save something newer. So the caller reads the row before it asks, and the
answer is saved only when the row is still the same. Otherwise GitHub is asked again.
"""
import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..clock import Clock
from ..db.models import PullRequest, PullRequestState, Repository, Review, ReviewState
from ..queue import changes
from ..queue.changes import FoundCommit
from ..worker import records
from ..worker.bridge import Bridge, BridgeError
from ..worker.records import plain, time_of
from .repositories import log_cancelled

type Database = Callable[..., Awaitable[Any]]  # as `Worker.db`
type Pull = dict[str, Any]  # PULL of bridge.py
type Seen = tuple[Any, ...]  # the columns of a row

COLUMNS = ("title", "author", "draft", "state", "opened_at", "merged_at", "closed_at")
TIMES_TO_ASK = 3


@dataclass(frozen=True)
class Report:
    """GitHub or the timer reported that a pull request can need a review."""
    at: datetime
    new_commit: str | None = None  # the event said that this commit is new


def fetch_pull_request(engine: sa.Engine, bridge: Bridge, clock: Clock, repository_id: int, number: int) -> int:
    """For a route of the API (a plain `def`): asks GitHub for one pull request, saves it and gives its id. It starts no
    review; a commit that is new ends the waiting review of an earlier one only when a team lead had asked for it.

    `BridgeError.code` is "not_found" when the repository has no pull request with this number. A closed one is saved
    as closed, and then `changes.request_review` refuses it.
    """
    async def database(change, *args):
        with Session(engine) as session:
            result = change(session, *args)
            session.commit()
            return result

    return asyncio.run(refresh(database, bridge, clock, repository_id, number))


async def refresh(database: Database, bridge: Bridge, clock: Clock, repository_id: int, number: int,
                  report: Report | None = None) -> int:
    """Asks GitHub for one pull request and saves it. With a `report` the pull request comes into the queue when the
    rules select it. A closed one always leaves the queue. Gives the id. Raises BridgeError."""
    repository, team = await database(_repository, repository_id)
    for _ in range(TIMES_TO_ASK):
        before = await database(_seen_one, repository_id, number)
        try:
            found = await bridge.call("select", number, repository=repository, team=team)
        except BridgeError as error:
            if error.code != "not_found" or not before:
                raise
            id = await database(_save_gone, repository_id, number, before, clock())
        else:
            id = await database(_save_one, repository_id, found, before, clock(), report)
        if id is not None:
            return id
    raise BridgeError("failed", f"The data of #{number} changed again and again")


def open_ones(session: Session, repository_id: int) -> dict[int, Seen]:
    """The known open pull requests by number, for `save_open`."""
    rows = session.scalars(sa.select(PullRequest).filter_by(repository_id=repository_id, state=PullRequestState.OPEN))
    return {row.number: _seen(row) for row in rows}


def save_open(session: Session, repository_id: int, found: dict[str, Any], before: dict[int, Seen],
              now: datetime) -> list[int]:
    """Saves the list of all open pull requests, and puts in what the rules select. Gives the numbers for which the list
    is not enough, so that `refresh` must ask: the ones that changed since `before` and the ones that are not open any
    more."""
    changes.hold_repository(session, repository_id)
    ask, selected = [], []
    for pull in found["pull_requests"]:
        id = _save(session, repository_id, pull, before.get(pull["number"]))
        if id is None:
            ask.append(pull["number"])
            continue
        not_before = _end_of_quiet_time(found, pull, now)
        if pull["selected"]:
            selected.append(FoundCommit(id, pull["head"], not_before))
        else:
            changes.put_in(session, id, pull["head"], now, not_before=not_before, selected=False)
    changes.put_in_all(session, repository_id, selected, now)
    return ask + sorted(before.keys() - {pull["number"] for pull in found["pull_requests"]})


def _repository(session: Session, repository_id: int) -> tuple[str, dict[str, Any]]:
    return session.get_one(Repository, repository_id).name, records.team_settings(session, repository_id)


def _seen(row: PullRequest | None) -> Seen | None:
    return row and (*(getattr(row, column) for column in COLUMNS), row.head_sha)


def _seen_one(session: Session, repository_id: int, number: int) -> Seen | None:
    return _seen(session.scalar(sa.select(PullRequest).filter_by(repository_id=repository_id, number=number)))


def _unchanged(session: Session, repository_id: int, number: int, before: Seen | None) -> tuple[bool, PullRequest]:
    """Locks the row, if there is one. Whether it is as `before`, and the row."""
    row = session.scalar(sa.select(PullRequest).filter_by(repository_id=repository_id, number=number)
                         .with_for_update().execution_options(populate_existing=True))
    return _seen(row) == before, row


def _save(session: Session, repository_id: int, pull: Pull, before: Seen | None) -> int | None:
    """Saves everything but the commit of a known pull request, which `put_in` saves. None: it changed since `before`.
    The repository is held."""
    unchanged, row = _unchanged(session, repository_id, pull["number"], before)
    if not unchanged:
        return None
    values = dict(zip(COLUMNS, (
        plain(pull["title"]), pull["author"], pull["draft"], PullRequestState(pull["state"].lower()),
        time_of(pull["created_at"]), time_of(pull["merged_at"]), time_of(pull["closed_at"])), strict=True))
    if not row:
        return session.scalar(insert(PullRequest).values(
            repository_id=repository_id, number=pull["number"], head_sha=pull["head"], **values)
            .on_conflict_do_nothing().returning(PullRequest.id))  # none: another process was first
    for column, value in values.items():
        setattr(row, column, value)
    session.flush()
    return row.id


def _save_one(session: Session, repository_id: int, found: dict[str, Any], before: Seen | None, now: datetime,
              report: Report | None) -> int | None:
    changes.hold_repository(session, repository_id)
    [pull] = found["pull_requests"]
    id = _save(session, repository_id, pull, before)
    if id is None:
        return None
    # A commit that no event has reported yet counts from now: its own event comes later.
    is_reported = report and report.new_commit == pull["head"]
    not_before = _end_of_quiet_time(found, pull, report.at if is_reported else now)
    changes.put_in(session, id, pull["head"], now, not_before=not_before,
                   selected=report is not None and pull["selected"])
    if pull["state"] != "OPEN":
        _end_waiting(session, id, now)
    elif is_reported and not_before:
        _wait_at_least_until(session, id, pull["head"], not_before)
    return id


def _save_gone(session: Session, repository_id: int, number: int, before: Seen, now: datetime) -> int | None:
    """GitHub has deleted a known pull request."""
    changes.hold_repository(session, repository_id)
    unchanged, row = _unchanged(session, repository_id, number, before)
    if not unchanged:
        return None
    if row.state is PullRequestState.OPEN:
        row.state, row.closed_at = PullRequestState.CLOSED, now
        session.flush()
        _end_waiting(session, row.id, now)
    return row.id


def _end_waiting(session: Session, pull_request_id: int, now: datetime) -> None:
    if review := changes.cancel_waiting(session, pull_request_id, now, reason=changes.PULL_REQUEST_CLOSED):
        log_cancelled(session, review, now)


def _end_of_quiet_time(found: dict[str, Any], pull: Pull, reported_at: datetime) -> datetime | None:
    """Only a pull request that has a review already waits for more commits."""
    return reported_at + timedelta(minutes=found["quiet_minutes"]) if pull["reviewed"] else None


def _wait_at_least_until(session: Session, pull_request_id: int, head: str, not_before: datetime) -> None:
    """The commit was in the queue before its own event came, so `put_in` left the quiet time as it was. The pull
    request is locked."""
    review = session.scalar(sa.select(Review).where(
        Review.pull_request_id == pull_request_id,
        sa.or_(Review.not_before.is_(None), Review.not_before < not_before),
        sa.or_(
            sa.and_(Review.state == ReviewState.WAITING, Review.head_sha == head, Review.attempt_count == 0,
                    Review.requested_at.is_(None)),
            sa.and_(Review.state == ReviewState.RUNNING, Review.head_sha != head))))  # for the review that follows
    if review:
        review.not_before = not_before
