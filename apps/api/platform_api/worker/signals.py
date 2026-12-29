"""What the bot shows on GitHub about a review that waits or runs: the reactions 👀 and 🚀, and while a limit of the
subscription is used up a comment and a commit status about the delay. Also the status of cancelled reviews.

It compares what GitHub should show with what the database says that it shows, so a stop of the server loses nothing.
The calls of the reviewer run beside the loop of the worker, which never waits for them:

- for one pull request there is one call at a time, and for all together at most `AT_ONCE`
- before each call the state is read again, because it can have waited for its turn
- after a refusal the same state is tried again with a growing pause; another wanted state is tried at once
"""
import asyncio
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

from ..db.models import PullRequest, Reaction, Repository, Review, ReviewState
from ..queue import changes
from ..queue.limits import Hold, hold_of
from . import records
from .bridge import BridgeError
from .records import Attempted, Subject

if TYPE_CHECKING:
    from .worker import Worker

AT_ONCE = 5  # calls
FIRST_PAUSE, LONGEST_PAUSE = timedelta(seconds=30), timedelta(hours=1)
SYMBOLS = {Reaction.EYES: "👀", Reaction.ROCKET: "🚀"}
CANCELLED_TEXT = "The review was cancelled"


def comment_text(hold: Hold) -> str:
    end = "when the limit resets"
    if hold.until:
        end = f"after {hold.until.astimezone(UTC):%a} {_day_and_time(hold.until)}"
    return f"⏳ The review is late: the limit of the Claude subscription is used up. It goes on {end}."


def status_text(hold: Hold) -> str:
    text = "⏳ Late: the subscription limit is used up"
    return f"{text}. Goes on after {_day_and_time(hold.until)}" if hold.until else text


def _day_and_time(time: datetime) -> str:
    time = time.astimezone(UTC)
    return f"{time.day} {time:%b, %H:%M} UTC"


# What is to be done. `key` names the work, and `wanted` the state that it brings.


@dataclass(frozen=True)
class OnGitHub:
    pull_request_id: int
    repository_id: int
    repository: str
    number: int  # of the pull request


@dataclass(frozen=True)
class CommitStatus:
    """The status of the commit of one review: `error` after its cancel, or `pending` with the text about the delay."""
    on: OnGitHub
    review_id: int
    head: str
    late: bool
    wanted: str  # the text

    @property
    def key(self) -> tuple[str, int]:
        return "late status" if self.late else "status", self.review_id


@dataclass(frozen=True)
class Shown:
    """The reaction and the comment of a pull request."""
    on: OnGitHub
    reaction: Reaction | None  # what GitHub has now, as far as the bot knows
    comment: str | None
    wanted: tuple[Reaction | None, str | None]

    @property
    def key(self) -> tuple[str, int]:
        return "signals", self.on.pull_request_id

    @property
    def different(self) -> list[str]:
        """The parts that are not as wanted."""
        pairs = zip(("reaction", "comment"), (self.reaction, self.comment), self.wanted, strict=True)
        return [part for part, there, wanted in pairs if there != wanted]


type Job = CommitStatus | Shown


# Rows. As in `records`, each function works in the transaction of `Worker.db`. Without the App there are no jobs.

ON_GITHUB = PullRequest.id, Repository.id, Repository.name, PullRequest.number
IN_QUEUE = Review.state.in_([ReviewState.WAITING, ReviewState.RUNNING])


def jobs(session: Session, now: datetime, unsure: Iterable[int]) -> list[Job]:
    """Everything that differs on GitHub from what it should show. `unsure`: the pull requests of which it is not known
    what GitHub shows."""
    hold = hold_of(session, now)
    statuses = [CommitStatus(OnGitHub(*on), id, head, False, CANCELLED_TEXT) for *on, id, head in session.execute(
        sa.select(*ON_GITHUB, Review.id, Review.head_sha)
        .select_from(Review).join(Review.pull_request).join(PullRequest.repository)
        .where(Review.state == ReviewState.CANCELLED, Review.status_pending, Repository.removed_at.is_(None))
        .order_by(Review.id))]
    if hold:
        text = status_text(hold)
        statuses += [CommitStatus(OnGitHub(*on), id, head, True, text) for *on, id, head in session.execute(
            sa.select(*ON_GITHUB, Review.id, Review.head_sha)
            .select_from(Review).join(Review.pull_request).join(PullRequest.repository)
            .where(Review.state == ReviewState.WAITING, Review.late_status.is_distinct_from(text),
                   Repository.removed_at.is_(None))
            .order_by(Review.id))]
    some = sa.or_(Review.id.is_not(None), PullRequest.reaction.is_not(None), PullRequest.late_comment.is_not(None),
                  PullRequest.id.in_(unsure))
    return statuses + [shown for shown in _shown(session, hold, some) if shown.different or shown.on.pull_request_id
                       in unsure]


def shown_now(session: Session, now: datetime, pull_request_id: int) -> Shown | None:
    return next(iter(_shown(session, hold_of(session, now), PullRequest.id == pull_request_id)), None)


def _shown(session: Session, hold: Hold | None, condition: sa.ColumnElement[bool]) -> list[Shown]:
    rows = session.execute(
        sa.select(*ON_GITHUB, PullRequest.reaction, PullRequest.late_comment, Review.state)
        .join(PullRequest.repository).outerjoin(Review, sa.and_(Review.pull_request_id == PullRequest.id, IN_QUEUE))
        .where(Repository.removed_at.is_(None), condition).order_by(PullRequest.id))
    return [Shown(OnGitHub(*on), reaction, comment, _wanted(state, comment, hold))
            for *on, reaction, comment, state in rows]


def _wanted(state: ReviewState | None, comment: str | None, hold: Hold | None) -> tuple[Reaction | None, str | None]:
    """`state` of the review in the queue. After the reset the comment stays as it is until the review starts."""
    if state is ReviewState.WAITING:
        return Reaction.EYES, comment_text(hold) if hold else comment
    return Reaction.ROCKET if state else None, None


def in_queue(session: Session) -> list[int]:
    return list(session.scalars(sa.select(Review.pull_request_id).where(IN_QUEUE)))


def is_removed(session: Session, repository_id: int) -> bool:
    return session.get_one(Repository, repository_id).removed_at is not None


def begin_status(session: Session, now: datetime, job: CommitStatus) -> bool:
    """Whether the status is still to be sent. It is saved before the call that the commit can have the status
    `pending`: when the answer is lost, a cancel must replace it all the same."""
    if changes.hold_repository(session, job.on.repository_id).removed_at:
        return False
    session.execute(sa.select(PullRequest.id).filter_by(id=job.on.pull_request_id).with_for_update())
    review = session.get_one(Review, job.review_id)  # it changes only under the lock of its pull request
    if not job.late:
        return review.state is ReviewState.CANCELLED and review.status_pending
    hold = hold_of(session, now)
    if review.state is not ReviewState.WAITING or not hold or status_text(hold) != job.wanted:
        return False
    review.status_pending = True
    session.flush()
    session.execute(sa.update(Review).values(status_pending=False).where(  # as in `dispatch`: it belongs to this review
        Review.pull_request_id == review.pull_request_id, Review.head_sha == review.head_sha,
        Review.state == ReviewState.CANCELLED, Review.status_pending))
    return True


def save_late_status(session: Session, review_id: int, text: str) -> None:
    session.execute(sa.update(Review).where(Review.id == review_id).values(late_status=text))


def save_shown(session: Session, pull_request_id: int, values: dict[str, Any]) -> None:
    if values:
        session.execute(sa.update(PullRequest).where(PullRequest.id == pull_request_id).values(values))


# The part of the worker


@dataclass(frozen=True)
class Pause:
    wanted: object  # the state that was tried: another one does not wait
    until: datetime
    length: timedelta


class Signals:
    def __init__(self, worker: "Worker"):
        self.worker = worker
        self._places = asyncio.Semaphore(AT_ONCE)
        self._busy: set[int] = set()  # the pull requests that a task works on
        self._follow_ups = 0  # the looks after the end of a task
        self._pauses: dict[tuple[str, int], Pause] = {}
        self._unsure: set[int] = set()  # the pull requests for which the last answer is not known
        self._statuses: dict[tuple[int, int, str], asyncio.Event] = {}  # the calls that run, see `_status_call`

    @property
    def running(self) -> bool:
        """Whether calls run, or the look after them that can start the next ones."""
        return bool(self._busy or self._follow_ups)

    async def recover(self) -> None:
        """At the start of the worker: the stop can have come between a change on GitHub and its saving."""
        self._unsure.update(await self.worker.db(in_queue))

    async def look(self) -> None:
        """Starts what is to be done and does not wait for it."""
        now = self.worker.clock()
        found = await self.worker.db(jobs, now, frozenset(self._unsure))
        keys = {job.key for job in found}
        self._pauses = {key: pause for key, pause in self._pauses.items() if key in keys}
        by_pull_request: dict[int, list[Job]] = {}
        for job in found:
            if job.on.pull_request_id not in self._busy and not self._pauses_now(job, now):
                by_pull_request.setdefault(job.on.pull_request_id, []).append(job)
        for pull_request_id, its_jobs in by_pull_request.items():
            self._busy.add(pull_request_id)
            self.worker.start(self._do(pull_request_id, its_jobs))

    async def wait_for_status(self, attempted: Attempted) -> None:
        """Before the reviewer starts: a status that is being sent now must not replace the one of the review. After
        `dispatch` no new call for this commit starts, see `begin_status`."""
        if call := self._statuses.get((attempted.repository_id, attempted.number, attempted.head)):
            await call.wait()

    async def _do(self, pull_request_id: int, its_jobs: list[Job]) -> None:
        try:
            for job in its_jobs:
                async with self._places:
                    await (self._send_status(job) if isinstance(job, CommitStatus) else self._show(job))
        finally:
            self._busy.discard(pull_request_id)
        self._follow_ups += 1
        try:
            await self.look()  # the state can have changed during the calls
        finally:
            self._follow_ups -= 1

    def _pauses_now(self, job: Job, now: datetime) -> bool:
        pause = self._pauses.get(job.key)
        return bool(pause and pause.wanted == job.wanted and now < pause.until)

    def _pause(self, job: Job, switched_off: bool = False) -> None:
        """`switched_off`: by the settings of the server. They can change, so it is tried again too."""
        before, length = self._pauses.get(job.key), LONGEST_PAUSE if switched_off else FIRST_PAUSE
        if before and before.wanted == job.wanted:
            length = min(before.length * 2, LONGEST_PAUSE)
        self._pauses[job.key] = Pause(job.wanted, self.worker.clock() + length, length)

    async def _problem(self, on: OnGitHub, key: str, text: str) -> None:
        if not await self.worker.db(is_removed, on.repository_id):  # then GitHub refuses everything, as it should
            await self.worker.problem(key, text, Subject(on.repository_id, on.number))

    # The status of a commit

    @asynccontextmanager
    async def _status_call(self, job: CommitStatus) -> AsyncIterator[None]:
        key, ended = (job.on.repository_id, job.on.number, job.head), asyncio.Event()
        self._statuses[key] = ended
        try:
            yield
        finally:
            del self._statuses[key]
            ended.set()

    async def _send_status(self, job: CommitStatus) -> None:
        worker, on, key = self.worker, job.on, f"{job.key[0]} {job.review_id}"
        async with self._status_call(job):  # before the question whether to send it: see `wait_for_status`
            if not await worker.db(begin_status, worker.clock(), job):
                return
            try:
                found = await worker.bridge.call("status", on.number, "pending" if job.late else "error", job.wanted,
                                                 "--head", job.head, repository=on.repository, timeout=20)
            except BridgeError as error:
                self._pause(job)
                about = "about the delay" if job.late else "of the cancelled review"
                return await self._problem(on, key, f"The status {about} of #{on.number} was not set: {error}")
            if not job.late:
                await worker.db(records.set_status_pending, job.review_id, False)
            elif found["set"]:
                await worker.db(save_late_status, job.review_id, job.wanted)
            else:
                self._pause(job, switched_off=True)
        worker.works(key)

    # The reaction and the comment

    async def _show(self, job: Shown) -> None:
        worker, on = self.worker, job.on
        job = await worker.db(shown_now, worker.clock(), on.pull_request_id)
        if not job or not job.different and on.pull_request_id not in self._unsure:
            return
        reaction, comment = job.wanted
        options = ["--reaction", reaction] if reaction else []
        options += ["--comment", comment] if comment else []
        self._unsure.add(on.pull_request_id)
        try:
            found = await worker.bridge.call("signals", on.number, *options, repository=on.repository, timeout=60)
        except BridgeError as error:
            found = {"refused": {part: str(error) for part in job.different or ["reaction"]}, "off": []}
        refused, off = found["refused"], found["off"]
        if "comment" not in off:  # else it is a dry run: nothing was read
            await worker.db(save_shown, on.pull_request_id, self._values(job, found))
        if refused:
            self._pause(job)
        else:
            self._unsure.discard(on.pull_request_id)
            if off:
                self._pause(job, switched_off=True)
        for part in ("reaction", "comment"):
            key = f"{part} {on.pull_request_id}"
            if part in refused:
                await self._problem(on, key, f"{self._failure(job, part)}: {refused[part]}")
            elif "reaction" in found or "comment" in found:
                worker.works(key)

    @staticmethod
    def _values(job: Shown, found: dict[str, Any]) -> dict[str, Any]:
        """The columns of the pull request. What GitHub took is saved as it was wanted, so that it is not sent again."""
        values = {}
        if "reaction" in found:
            values["reaction"] = Reaction(found["reaction"]) if found["reaction"] else None
        if "comment" in found:
            there = found["comment"]
            values["late_comment_id"] = there and there["id"]
            values["late_comment"] = there and (there["text"] if "comment" in found["refused"] else job.wanted[1])
        return values

    @staticmethod
    def _failure(job: Shown, part: str) -> str:
        reaction, comment = job.wanted
        if part == "comment":
            return f"The comment about the delay of #{job.on.number} was not {'written' if comment else 'deleted'}"
        symbol = SYMBOLS.get(reaction or job.reaction)
        return (f"The reaction {symbol + ' ' if symbol else ''}of #{job.on.number} was not "
                f"{'set' if reaction else 'removed'}")
