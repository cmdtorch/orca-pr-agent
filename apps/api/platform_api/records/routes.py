"""The routes that only read: one review, the list of reviews, the choices of its filters, the open pull requests and
the log.

A period is `from` and `to`: days in UTC, for example `2026-01-10`, both included and both optional. A filter by a name
that does not exist finds nothing.
"""
import asyncio
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any, Literal

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, BeforeValidator, ConfigDict
from pydantic_core import PydanticCustomError
from sqlalchemy.orm import InstrumentedAttribute, aliased, contains_eager, joinedload, selectinload

from ..db.models import (
    Attempt,
    Finding,
    LogEntry,
    PullRequest,
    PullRequestState,
    Repository,
    Review,
    ReviewState,
)
from ..queue_api.routes import BIGGEST_NUMBER, ReviewId, StepAnswer, steps_of
from ..triggers import repositories
from ..web import ApiError, ClockOfServer, DbSession, SettingsOfServer, no_answer
from ..worker.bridge import Bridge, BridgeError
from ..worker.records import REVIEW_TOKENS

router = APIRouter(prefix="/api/v1")

REVIEWS_ON_PAGE = 50
ENTRIES_ON_PAGE = 100

# The tokens of all reviews of a pull request, as a column of a statement that selects from `PullRequest`. NULL when no
# attempt has a number.
PULL_REQUEST_TOKENS = (sa.select(sa.func.sum(Attempt.tokens)).join(Attempt.review)
                       .where(Review.pull_request_id == PullRequest.id).correlate(PullRequest).scalar_subquery())

type Verdict = Literal["ready", "not ready"]
type ReviewSort = Literal["pull_request", "author", "queued_at", "findings", "reviews", "tokens"]
type Direction = Literal["asc", "desc"]
type OpenState = Literal["draft", "no review yet", "ready", "not ready"]


# Filters, search, order and pages


def _day(value: Any) -> date:
    """Only a day: pydantic alone takes "5" as a number of seconds."""
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise PydanticCustomError("day", "A day has the form 2026-01-10") from None


Day = Annotated[date, BeforeValidator(_day)]
Name = Annotated[str | None, Query(pattern=r"^[^\x00]*$")]  # PostgreSQL refuses to compare a text with this character
Search = Annotated[str | None, Query(pattern=r"^[^\x00]*$", max_length=200)]
Page = Annotated[int, Query(ge=1)]


@dataclass(frozen=True)
class Period:
    start: datetime | None
    end: datetime | None  # not included

    def of(self, column: InstrumentedAttribute[datetime]) -> list[sa.ColumnElement[bool]]:
        """The conditions for the time in `column`."""
        return ([column >= self.start] if self.start else []) + ([column < self.end] if self.end else [])


def _period(first: Annotated[Day | None, Query(alias="from")] = None,
            last: Annotated[Day | None, Query(alias="to")] = None) -> Period:
    if first and last and first > last:
        raise ApiError(422, "`from` is after `to`", "from")
    return Period(_midnight(first) if first else None,
                  _midnight(last + timedelta(days=1)) if last and last < date.max else None)


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time(), UTC)


InPeriod = Annotated[Period, Depends(_period)]


def _holds(text: sa.ColumnElement[str], search: str) -> sa.ColumnElement[bool]:
    """Whether `text` holds `search` in any letter case. The signs of a pattern, such as `%`, count as plain signs."""
    return text.icontains(search, autoescape=True)


def _ordered(query: sa.Select, direction: Direction, id: sa.ColumnElement[int],
             *criteria: sa.ColumnElement) -> sa.Select:
    """Empty values come last in both directions. The `id` comes after the criteria, so no entry is on two pages."""
    turn = sa.asc if direction == "asc" else sa.desc
    return query.order_by(*(turn(column).nulls_last() for column in (*criteria, id)))


def _on_page(query: sa.Select, page: int, size: int) -> sa.Select:
    return query.limit(size).offset(min(page - 1, BIGGEST_NUMBER) * size)


# Reviews


class FromRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class AttemptAnswer(BaseModel):
    number: int  # over the whole review: a request of a team lead does not start it again
    started_at: datetime  # the step `started`
    finished_at: datetime | None
    error: str | None
    steps: list[StepAnswer]  # the steps after `started`


class FindingAnswer(FromRow):
    severity: str
    category: str
    confidence: int
    confirmed: bool  # false: the confidence was below `min_confidence`
    title: str
    text: str
    file: str
    line: int


class HistoryEntry(BaseModel):
    id: int
    number: int  # in the order of time: 1 is the first review of the pull request
    state: ReviewState
    verdict: Verdict | None  # only its own
    findings: int | None  # the ones that were not confirmed included; null: no verdict
    commit: str
    queued_at: datetime


class ReviewAnswer(BaseModel):
    id: int
    repository: str
    number: int  # of the pull request
    title: str
    author: str | None  # null: the account was deleted on GitHub
    commit: str
    url: str  # the review on GitHub, or the pull request when nothing was published
    state: ReviewState
    queued_at: datetime  # the step `queued`
    finished_at: datetime | None
    published_at: datetime | None
    verdict: Verdict | None
    risk: str | None
    summary: str | None
    model: str | None
    duration_seconds: float | None
    error: str | None  # of the last attempt
    note: str | None  # why a review that is done published nothing
    cancelled_by: str | None  # the login of a team lead; in a running review: the worker is stopping it
    cancel_reason: str | None  # of a cancel by the system
    tokens: int | None  # of all attempts, with the cache; null: not known, which is not 0
    findings: list[FindingAnswer]
    attempts: list[AttemptAnswer]
    history: list[HistoryEntry]  # all reviews of the pull request, this one included, the newest first
    history_tokens: int | None  # of all of them; null: not known, which is not 0


class ReviewedPullRequest(BaseModel):
    """A pull request with its last review. When the last review has a `note`, the earlier verdict still holds: the
    verdict, the risk and the findings are the ones of the last earlier review with a verdict."""
    review_id: int  # the last review
    repository: str
    number: int
    title: str
    author: str | None
    queued_at: datetime  # of the last review
    state: ReviewState  # of the last review
    verdict: Verdict | None
    risk: str | None
    findings: int | None  # the ones that were not confirmed included; null: no verdict
    findings_before: int | None  # of the review with a verdict before that one; null: there is none
    reviews: int
    tokens: int | None  # of all reviews of the pull request; null: not known, which is not 0
    url: str  # the last review on GitHub, or the pull request when nothing was published


class ReviewPage(BaseModel):
    total: int  # on all pages
    pull_requests: list[ReviewedPullRequest]


def pull_request_url(repository: str, number: int) -> str:
    return f"https://github.com/{repository}/pull/{number}"


def verdict(ready: bool | None) -> Verdict | None:
    return None if ready is None else "ready" if ready else "not ready"


def _about(review: Review) -> dict[str, Any]:
    """What the list and the full answer have in common."""
    pull_request = review.pull_request
    repository = pull_request.repository.name
    return {"repository": repository, "number": pull_request.number, "title": pull_request.title,
            "author": pull_request.author, "queued_at": review.queued_at, "state": review.state,
            "url": review.url or pull_request_url(repository, pull_request.number)}


@router.get("/reviews/{review_id}")
def read_review(review_id: ReviewId, session: DbSession) -> ReviewAnswer:
    """One review in full, also of a repository that has the App no more."""
    review = session.get(Review, review_id, options=[
        joinedload(Review.pull_request).joinedload(PullRequest.repository),
        selectinload(Review.attempts).selectinload(Attempt.steps), selectinload(Review.findings)])
    if not review:
        raise ApiError(404, "The review does not exist")
    attempts = [AttemptAnswer(number=attempt.number, started_at=attempt.started_at, finished_at=attempt.finished_at,
                              error=attempt.error, steps=steps_of(attempt)) for attempt in review.attempts]
    return ReviewAnswer(
        **_about(review), id=review.id, verdict=verdict(review.ready), risk=review.risk, commit=review.head_sha,
        finished_at=review.finished_at, published_at=review.published_at, summary=review.summary, model=review.model,
        duration_seconds=review.duration_seconds, error=review.error, note=review.note,
        cancelled_by=review.cancelled_by, cancel_reason=review.cancel_reason,
        tokens=session.scalar(sa.select(REVIEW_TOKENS).where(Review.id == review_id)),
        findings=[FindingAnswer.model_validate(finding) for finding in review.findings], attempts=attempts,
        history=_history(session, review.pull_request_id),
        history_tokens=session.scalar(sa.select(PULL_REQUEST_TOKENS).where(PullRequest.id == review.pull_request_id)))


def _history(session: DbSession, pull_request_id: int) -> list[HistoryEntry]:
    rows = session.execute(
        sa.select(Review.id, Review.state, Review.ready, Review.head_sha, Review.queued_at, _findings_of(Review.id))
        .where(Review.pull_request_id == pull_request_id).order_by(Review.queued_at.desc(), Review.id.desc())).all()
    return [HistoryEntry(id=id, number=number, state=state, verdict=verdict(ready), commit=commit, queued_at=queued_at,
                         findings=None if ready is None else findings)
            for number, (id, state, ready, commit, queued_at, findings) in zip(range(len(rows), 0, -1), rows)]


def _newest_first(*columns: Any) -> sa.Select:
    """The reviews with `place`: 1 is the newest one of its pull request."""
    place = sa.func.row_number().over(partition_by=Review.pull_request_id,
                                      order_by=(Review.queued_at.desc(), Review.id.desc()))
    return sa.select(Review.id, Review.pull_request_id, place.label("place"), *columns)


def _findings_of(review_id: sa.ColumnElement[int]) -> sa.ColumnElement[int | None]:
    """NULL when there is no review."""
    count = sa.select(sa.func.count(Finding.id)).where(Finding.review_id == review_id).scalar_subquery()
    return sa.case((review_id.is_not(None), count))


@router.get("/reviews")
def list_reviews(session: DbSession, period: InPeriod, repository: Name = None, author: Name = None,
                 state: ReviewState | None = None, search: Search = None, sort: ReviewSort = "queued_at",
                 direction: Direction = "desc", page: Page = 1) -> ReviewPage:
    """The pull requests that have a review, 50 on a page, the newest last review first. The state and the period are
    the ones of the last review: the one that came into the queue last. `search` is a part of the title, or of `#` with
    the number."""
    conditions = period.of(Review.queued_at)
    if repository is not None:
        conditions.append(Repository.name == repository)
    if author is not None:
        conditions.append(PullRequest.author == author)
    if state:
        conditions.append(Review.state == state)
    if search:
        number = sa.literal("#") + sa.cast(PullRequest.number, sa.Text)
        conditions.append(_holds(PullRequest.title, search) | _holds(number, search))

    last = _newest_first(sa.func.count().over(partition_by=Review.pull_request_id).label("reviews")).subquery("last")

    def matching(query: sa.Select) -> sa.Select:
        """`Review` is the last review of its pull request. The conditions come after this choice."""
        return (query.join(last, sa.and_(last.c.id == Review.id, last.c.place == 1))
                .join(Review.pull_request).join(PullRequest.repository).where(*conditions))

    # Of its own, or an earlier one holds: a merge of the base branch has the `url` of that review, a dry run has none.
    has_verdict = sa.or_(Review.ready.is_not(None), sa.and_(Review.note.is_not(None), Review.url.is_not(None)))
    judged = _newest_first(Review.ready, Review.risk).where(Review.ready.is_not(None))
    valid, before = judged.subquery("valid"), judged.subquery("before")
    findings, findings_before = _findings_of(valid.c.id), _findings_of(before.c.id)
    criteria: dict[ReviewSort, tuple[sa.ColumnElement, ...]] = {
        "pull_request": (sa.func.lower(Repository.name), PullRequest.number),
        "author": (sa.func.lower(PullRequest.author),),
        "queued_at": (Review.queued_at,),
        "findings": (findings,),
        "reviews": (last.c.reviews,),
        "tokens": (PULL_REQUEST_TOKENS,),
    }
    total = session.scalar(matching(sa.select(sa.func.count(Review.id))))
    rows = session.execute(_on_page(_ordered(
        matching(sa.select(Review, valid.c.ready, valid.c.risk, findings, findings_before, last.c.reviews,
                           PULL_REQUEST_TOKENS))
        .outerjoin(valid, sa.and_(valid.c.pull_request_id == PullRequest.id, valid.c.place == 1, has_verdict))
        .outerjoin(before, sa.and_(before.c.pull_request_id == PullRequest.id,
                                   before.c.place == sa.case((has_verdict, 2), else_=1)))
        .options(contains_eager(Review.pull_request).contains_eager(PullRequest.repository)),
        direction, Review.id, *criteria[sort]), page, REVIEWS_ON_PAGE))
    return ReviewPage(total=total, pull_requests=[
        ReviewedPullRequest(**_about(review), review_id=review.id, verdict=verdict(ready), risk=risk, findings=found,
                            findings_before=found_before, reviews=reviews, tokens=tokens)
        for review, ready, risk, found, found_before, reviews, tokens in rows])


class ChoicesAnswer(BaseModel):
    """In the order of the alphabet."""
    repositories: list[str]  # also the ones that are off or without the App
    authors: list[str]  # of all pull requests


@router.get("/choices")
def list_choices(session: DbSession) -> ChoicesAnswer:
    """What the filters by repository and author offer: every one that the product knows."""
    def names(column: InstrumentedAttribute) -> list[str]:
        return list(session.scalars(sa.select(column).where(column.is_not(None)).group_by(column)
                                    .order_by(sa.func.lower(column), column)))

    return ChoicesAnswer(repositories=names(Repository.name), authors=names(PullRequest.author))


# Open pull requests


class OpenPullRequest(BaseModel):
    repository: str
    number: int
    title: str
    author: str | None
    url: str
    opened_at: datetime
    age_seconds: int
    state: OpenState
    last_commit_reviewed: bool  # false with `ready` or `not ready`: the state is the one of an earlier commit
    review_id: int | None  # the last published review


@router.get("/pull-requests")
def list_open_pull_requests(session: DbSession, clock: ClockOfServer,
                            settings: SettingsOfServer) -> list[OpenPullRequest]:
    """The open pull requests of all repositories that are on, the oldest first."""
    installed = repositories.installed(session)
    session.rollback()  # no transaction stays open while the reviewer works
    try:
        skip_repos = asyncio.run(repositories.read_skip_repos(Bridge(settings)))
    except BridgeError as error:
        raise no_answer(settings, "The settings of the server were not read", error) from None
    on = [id for name, (id, is_on) in installed.items() if is_on and not repositories.is_skipped(name, skip_repos)]

    published = aliased(Review)
    of_pull_request = sa.select(Review).where(Review.pull_request_id == PullRequest.id).correlate(PullRequest)
    last_published = (of_pull_request.with_only_columns(Review.id).where(Review.published_at.is_not(None))
                      .order_by(Review.published_at.desc(), Review.id.desc()).limit(1).scalar_subquery())
    # After a merge of the base branch the earlier review holds for the new commit too: such a review published nothing,
    # but it has the `url` of the earlier one. A dry run has none.
    last_reviewed = (of_pull_request.with_only_columns(Review.head_sha)
                     .where(Review.state == ReviewState.DONE, Review.url.is_not(None))
                     .order_by(Review.finished_at.desc(), Review.id.desc()).limit(1).scalar_subquery())
    now = clock()
    return [
        OpenPullRequest(
            repository=repository, number=pull_request.number, title=pull_request.title, author=pull_request.author,
            url=pull_request_url(repository, pull_request.number), opened_at=pull_request.opened_at,
            age_seconds=max(0, int((now - pull_request.opened_at).total_seconds())),
            state="draft" if pull_request.draft else verdict(ready) or "no review yet",
            last_commit_reviewed=reviewed == pull_request.head_sha, review_id=review_id)
        for pull_request, repository, review_id, ready, reviewed in session.execute(
            sa.select(PullRequest, Repository.name, published.id, published.ready, last_reviewed)
            .join(PullRequest.repository).outerjoin(published, published.id == last_published)
            .where(PullRequest.repository_id.in_(on), PullRequest.state == PullRequestState.OPEN)
            .order_by(PullRequest.opened_at, PullRequest.id))]


# The log


class LogAnswer(BaseModel):
    id: int
    at: datetime
    text: str
    problem: bool  # an operation of the bot failed, or an event was refused
    login: str | None  # only for an action of a team lead
    repository: str | None
    number: int | None  # of the pull request


class LogPage(BaseModel):
    total: int  # on all pages
    entries: list[LogAnswer]


@router.get("/log")
def read_log(session: DbSession, period: InPeriod, repository: Name = None, only_problems: bool = False,
             search: Search = None, direction: Direction = "desc", page: Page = 1) -> LogPage:
    """100 on a page, the newest first. `search` is a part of the text."""
    conditions = period.of(LogEntry.at)
    if repository is not None:
        conditions.append(LogEntry.repository_id
                          == sa.select(Repository.id).where(Repository.name == repository).scalar_subquery())
    if only_problems:
        conditions.append(LogEntry.problem)
    if search:
        conditions.append(_holds(LogEntry.text, search))
    total = session.scalar(sa.select(sa.func.count(LogEntry.id)).where(*conditions))
    entries = session.scalars(_on_page(_ordered(
        sa.select(LogEntry).where(*conditions).options(joinedload(LogEntry.repository)),
        direction, LogEntry.id, LogEntry.at), page, ENTRIES_ON_PAGE))
    return LogPage(total=total, entries=[
        LogAnswer(id=entry.id, at=entry.at, text=entry.text, problem=entry.problem, login=entry.login,
                  repository=entry.repository.name if entry.repository else None, number=entry.pull_request_number)
        for entry in entries])
