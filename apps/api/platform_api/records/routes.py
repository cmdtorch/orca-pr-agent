"""The routes that only read: one review, the list of reviews, the choices of its filters, the open pull requests and
the log.

A period is `from` and `to`: days in UTC, for example `2026-01-10`, both included and both optional. A filter by a name
that does not exist finds nothing.
"""
import asyncio
from collections.abc import Sequence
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

type Verdict = Literal["ready", "not ready"]
type OpenState = Literal["draft", "no review yet", "ready", "not ready"]


# Filters and pages


def _day(value: Any) -> date:
    """Only a day: pydantic alone takes "5" as a number of seconds."""
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise PydanticCustomError("day", "A day has the form 2026-01-10") from None


Day = Annotated[date, BeforeValidator(_day)]
Name = Annotated[str | None, Query(pattern=r"^[^\x00]*$")]  # PostgreSQL refuses to compare a text with this character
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


class ReviewEntry(BaseModel):
    id: int
    repository: str
    number: int  # of the pull request
    title: str
    author: str | None
    queued_at: datetime
    state: ReviewState
    verdict: Verdict | None
    risk: str | None
    findings: int  # the ones that were not confirmed included
    tokens: int | None  # as in the full answer
    url: str  # the review on GitHub, or the pull request when nothing was published


class ReviewPage(BaseModel):
    total: int  # on all pages
    reviews: list[ReviewEntry]


def pull_request_url(repository: str, number: int) -> str:
    return f"https://github.com/{repository}/pull/{number}"


def verdict(ready: bool | None) -> Verdict | None:
    return None if ready is None else "ready" if ready else "not ready"


def _about(review: Review) -> dict[str, Any]:
    """What the list and the full answer have in common."""
    pull_request = review.pull_request
    repository = pull_request.repository.name
    return {"id": review.id, "repository": repository, "number": pull_request.number, "title": pull_request.title,
            "author": pull_request.author, "queued_at": review.queued_at, "state": review.state,
            "verdict": verdict(review.ready), "risk": review.risk,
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
        **_about(review), commit=review.head_sha, finished_at=review.finished_at, published_at=review.published_at,
        summary=review.summary, model=review.model, duration_seconds=review.duration_seconds, error=review.error,
        note=review.note, cancelled_by=review.cancelled_by, cancel_reason=review.cancel_reason,
        tokens=session.scalar(sa.select(REVIEW_TOKENS).where(Review.id == review_id)),
        findings=[FindingAnswer.model_validate(finding) for finding in review.findings], attempts=attempts)


@router.get("/reviews")
def list_reviews(session: DbSession, period: InPeriod, repository: Name = None, author: Name = None,
                 state: ReviewState | None = None, page: Page = 1) -> ReviewPage:
    """50 on a page, the newest first. The time at which a review came into the queue gives the order and the period."""
    conditions = period.of(Review.queued_at)
    if repository is not None:
        conditions.append(Repository.name == repository)
    if author is not None:
        conditions.append(PullRequest.author == author)
    if state:
        conditions.append(Review.state == state)

    def matching(query: sa.Select) -> sa.Select:
        return query.join(Review.pull_request).join(PullRequest.repository).where(*conditions)

    total = session.scalar(matching(sa.select(sa.func.count(Review.id))))
    rows = session.execute(_on_page(
        matching(sa.select(Review, REVIEW_TOKENS))
        .options(contains_eager(Review.pull_request).contains_eager(PullRequest.repository))
        .order_by(Review.queued_at.desc(), Review.id.desc()), page, REVIEWS_ON_PAGE)).all()
    findings = _count_findings(session, [review.id for review, _ in rows])
    return ReviewPage(total=total, reviews=[
        ReviewEntry(**_about(review), findings=findings.get(review.id, 0), tokens=tokens)
        for review, tokens in rows])


def _count_findings(session: DbSession, review_ids: Sequence[int]) -> dict[int, int]:
    return {id: count for id, count in session.execute(
        sa.select(Finding.review_id, sa.func.count()).where(Finding.review_id.in_(review_ids))
        .group_by(Finding.review_id))}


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
             page: Page = 1) -> LogPage:
    """100 on a page, the newest first."""
    conditions = period.of(LogEntry.at)
    if repository is not None:
        conditions.append(LogEntry.repository_id
                          == sa.select(Repository.id).where(Repository.name == repository).scalar_subquery())
    if only_problems:
        conditions.append(LogEntry.problem)
    total = session.scalar(sa.select(sa.func.count(LogEntry.id)).where(*conditions))
    entries = session.scalars(_on_page(
        sa.select(LogEntry).where(*conditions).options(joinedload(LogEntry.repository))
        .order_by(LogEntry.at.desc(), LogEntry.id.desc()), page, ENTRIES_ON_PAGE))
    return LogPage(total=total, entries=[
        LogAnswer(id=entry.id, at=entry.at, text=entry.text, problem=entry.problem, login=entry.login,
                  repository=entry.repository.name if entry.repository else None, number=entry.pull_request_number)
        for entry in entries])
