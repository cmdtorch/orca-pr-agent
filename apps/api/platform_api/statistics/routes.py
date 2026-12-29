"""The statistics of the last days. The database counts; no review is loaded.

- A review counts on the day in UTC on which it was published on GitHub. One that published nothing does not count.
- Every number of findings includes the ones that were not confirmed, as in the list of reviews.
- A review without a number of tokens is in no sum and no average of tokens. Without any number both are null.
"""
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import InstrumentedAttribute

from ..db.models import Finding, PullRequest, PullRequestState, Repository, Review
from ..records.routes import Name, Period
from ..web import ClockOfServer, DbSession
from ..worker.records import REVIEW_TOKENS

router = APIRouter(prefix="/api/v1")

SEVERITIES = ("critical", "major", "minor")

Days = Annotated[int, Query(ge=1, le=365)]
type Conditions = Sequence[sa.ColumnElement[bool]]

TOKENS = (sa.cast(sa.func.sum(REVIEW_TOKENS), sa.BigInteger), sa.cast(sa.func.avg(REVIEW_TOKENS), sa.Double))


class Totals(BaseModel):
    reviews: int
    pull_requests: int  # with a review in the period
    findings: int
    ready_percent: float | None  # not rounded; null: no reviews
    tokens: int | None  # null: not known
    tokens_per_review: float | None  # not rounded; only of the reviews with a number


class Medians(BaseModel):
    """In seconds. Null: nothing to measure."""
    first_review_seconds: float | None  # from opening; of the reviewed pull requests that were opened in the period
    merge_seconds: float | None  # from opening; of the pull requests that were merged in the period
    review_seconds: float | None  # the duration of the reviews


class DayAnswer(BaseModel):
    day: date
    reviews: int


class FindingGroup(BaseModel):
    name: str
    findings: int


class ReviewGroup(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)  # the answer always has every field

    name: str | None  # null: the account of the author was deleted on GitHub
    reviews: int = 0
    pull_requests: int = 0  # with a review in the period
    open_pull_requests: int = 0  # now, also without a review; only of repositories that are on
    findings: int = 0
    critical_findings: int = 0
    ready_reviews: int = 0
    tokens: int | None = None  # null: not known
    tokens_per_review: float | None = None  # not rounded; only of the reviews with a number


class StatisticsAnswer(BaseModel):
    first: date = Field(serialization_alias="from")
    last: date = Field(serialization_alias="to")  # today
    totals: Totals
    medians: Medians
    days: list[DayAnswer]  # all days of the period, the oldest first
    severities: list[FindingGroup]  # always all of them, the worst first
    categories: list[FindingGroup]  # only with findings, the most first
    repositories: list[ReviewGroup]  # with a review in the period or an open pull request, the most reviews first
    authors: list[ReviewGroup]  # the same


@router.get("/statistics")
def read_statistics(session: DbSession, clock: ClockOfServer, days: Days = 30,
                    repository: Name = None) -> StatisticsAnswer:
    """The last `days` days in UTC, today included, for all repositories or for one."""
    # All queries see the same data, so the parts of the answer agree while the worker publishes.
    session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    today = clock().date()
    first = today - timedelta(days=days - 1)
    midnight = datetime.combine(first, time(), UTC)
    period = Period(midnight, midnight + timedelta(days=days))
    of_repository = [Repository.name == repository] if repository is not None else []
    published = [*period.of(Review.published_at), *of_repository]

    repositories = _groups(session, Repository.name, published, of_repository)
    reviews = sum(group.reviews for group in repositories)
    ready = sum(group.ready_reviews for group in repositories)
    tokens, tokens_per_review = session.execute(_of_reviews(sa.select(*TOKENS).select_from(Review), published)).one()
    per_day = _reviews_per_day(session, published)
    severities = dict.fromkeys(SEVERITIES, 0) | _findings_by(session, Finding.severity, published)
    return StatisticsAnswer(
        first=first, last=today,
        totals=Totals(  # a pull request has one repository, so the sums count nothing twice
            reviews=reviews, pull_requests=sum(group.pull_requests for group in repositories),
            findings=sum(group.findings for group in repositories),
            ready_percent=100 * ready / reviews if reviews else None,
            tokens=tokens, tokens_per_review=tokens_per_review),
        medians=_medians(session, period, published, of_repository),
        days=[DayAnswer(day=day, reviews=per_day.get(day, 0))
              for day in (first + timedelta(days=number) for number in range(days))],
        severities=_finding_groups(severities),
        categories=_finding_groups(_findings_by(session, Finding.category, published)),
        repositories=repositories, authors=_groups(session, PullRequest.author, published, of_repository))


def _of_reviews(query: sa.Select, published: Conditions) -> sa.Select:
    """`query`, which selects from the reviews, only for the ones that count."""
    return query.join(Review.pull_request).join(PullRequest.repository).where(*published)


def _reviews_per_day(session: DbSession, published: Conditions) -> dict[date, int]:
    day = sa.cast(sa.func.timezone("UTC", Review.published_at), sa.Date)
    query = _of_reviews(sa.select(day, sa.func.count()).select_from(Review), published).group_by(day)
    return {day: count for day, count in session.execute(query)}


def _findings_by(session: DbSession, column: InstrumentedAttribute[str], published: Conditions) -> dict[str, int]:
    number = sa.func.count()
    query = sa.select(column, number).select_from(Finding).join(Review, Review.id == Finding.review_id)
    query = _of_reviews(query, published).group_by(column).order_by(number.desc(), column)
    return {name: count for name, count in session.execute(query)}


def _finding_groups(found: dict[str, int]) -> list[FindingGroup]:
    return [FindingGroup(name=name, findings=count) for name, count in found.items()]


def _groups(session: DbSession, column: InstrumentedAttribute, published: Conditions,
            of_repository: Conditions) -> list[ReviewGroup]:
    """The numbers for each repository or author: `column`."""
    counted = _of_reviews(sa.select(Review.id), published)
    of_review = (sa.select(Finding.review_id, sa.func.count().label("all"),
                           sa.func.count().filter(Finding.severity == "critical").label("critical"))
                 .where(Finding.review_id.in_(counted)).group_by(Finding.review_id).subquery())
    query = _of_reviews(
        sa.select(column, sa.func.count(), sa.func.count(PullRequest.id.distinct()),
                  sa.func.coalesce(sa.func.sum(of_review.c.all), 0),
                  sa.func.coalesce(sa.func.sum(of_review.c.critical), 0),
                  sa.func.count().filter(Review.ready), *TOKENS)
        .select_from(Review).outerjoin(of_review, of_review.c.review_id == Review.id), published).group_by(column)
    groups = {name: ReviewGroup(name=name, reviews=reviews, pull_requests=pull_requests, findings=findings,
                                critical_findings=critical, ready_reviews=ready,
                                tokens=tokens, tokens_per_review=per_review)
              for name, reviews, pull_requests, findings, critical, ready, tokens, per_review
              in session.execute(query)}
    # The bot does not follow the pull requests of a repository that is off or removed: "open" can be long out of date.
    still_open = (sa.select(column, sa.func.count()).select_from(PullRequest).join(PullRequest.repository)
                  .where(PullRequest.state == PullRequestState.OPEN, Repository.is_on, Repository.removed_at.is_(None),
                         *of_repository).group_by(column))
    for name, count in session.execute(still_open):
        groups.setdefault(name, ReviewGroup(name=name)).open_pull_requests = count
    return sorted(groups.values(), key=lambda group: (-group.reviews, group.name is None, group.name))


def _medians(session: DbSession, period: Period, published: Conditions, of_repository: Conditions) -> Medians:
    first_review = (sa.select(sa.func.min(Review.published_at)).where(Review.pull_request_id == PullRequest.id)
                    .correlate(PullRequest).scalar_subquery())  # ever, not only in the period

    def since_opening(end: sa.ColumnElement[datetime], *conditions: sa.ColumnElement[bool]) -> float | None:
        return session.scalar(sa.select(_median(sa.extract("epoch", end - PullRequest.opened_at)))
                              .select_from(PullRequest).join(PullRequest.repository)
                              .where(*conditions, *of_repository))

    return Medians(
        first_review_seconds=since_opening(first_review, *period.of(PullRequest.opened_at)),
        merge_seconds=since_opening(PullRequest.merged_at, *period.of(PullRequest.merged_at)),
        review_seconds=session.scalar(
            _of_reviews(sa.select(_median(Review.duration_seconds)).select_from(Review), published)))


def _median(value: sa.ColumnElement) -> sa.ColumnElement[float | None]:
    """It passes over empty values. Without any other value it is empty."""
    return sa.func.percentile_cont(0.5).within_group(sa.cast(value, sa.Double))
