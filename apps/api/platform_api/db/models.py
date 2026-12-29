"""The tables of the product.

- Every time is in UTC and comes from the `Clock` of the caller. The database sets none by itself.
- Nothing deletes repositories, pull requests, reviews, attempts, steps, findings or log entries.
"""
from datetime import datetime
from enum import StrEnum
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    metadata = sa.MetaData(naming_convention={
        "pk": "pk_%(table_name)s", "fk": "fk_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s", "ix": "ix_%(table_name)s_%(column_0_N_name)s"})
    type_annotation_map = {str: sa.Text, datetime: sa.DateTime(timezone=True)}


def one_of(values: type[StrEnum], name: str) -> sa.Enum:
    """Text with a check in the database, so that a new value needs only a changed check."""
    return sa.Enum(values, name=name, native_enum=False, create_constraint=True, length=20,
                   values_callable=lambda members: [member.value for member in members])


# Accounts and sign-in


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str]  # as it was created; compare with `func.lower(Account.login) == login.lower()`
    password_hash: Mapped[str]  # Argon2id
    created_at: Mapped[datetime]
    blocked_at: Mapped[datetime | None]  # empty: the account is active
    last_sign_in_at: Mapped[datetime | None]

    __table_args__ = (sa.Index("uq_accounts_login", sa.text("lower(login)"), unique=True),)


class SignInSession(Base):
    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(primary_key=True)  # SHA-256 of the token in the cookie, as hex
    account_id: Mapped[int] = mapped_column(sa.ForeignKey("accounts.id"), index=True)
    created_at: Mapped[datetime]
    last_used_at: Mapped[datetime]  # the session ends 7 days after it

    account: Mapped[Account] = relationship()


class SignInFailure(Base):
    """A wrong password. The login can be one that does not exist."""
    __tablename__ = "sign_in_failures"

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str]  # in lower case
    failed_at: Mapped[datetime]

    __table_args__ = (sa.Index(None, "login", "failed_at"),)


# Repositories and settings


class Repository(Base):
    __tablename__ = "repositories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)  # "owner/name"
    is_on: Mapped[bool] = mapped_column(default=True)  # the switch of the team leads. `skip_repos` is not here
    installed_at: Mapped[datetime]  # of the last installation: older pull requests are left alone
    removed_at: Mapped[datetime | None]  # the App was removed; empty again after a new installation


class CommonSetting(Base):
    """A value of the team leads for all repositories. A setting without a row comes from another place."""
    __tablename__ = "common_settings"

    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB)


class RepositorySetting(Base):
    """A value of the team leads for one repository."""
    __tablename__ = "repository_settings"

    repository_id: Mapped[int] = mapped_column(sa.ForeignKey("repositories.id"), primary_key=True)
    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB)

    repository: Mapped[Repository] = relationship()


# Pull requests and reviews


class PullRequestState(StrEnum):
    OPEN = "open"
    MERGED = "merged"
    CLOSED = "closed"  # without a merge


class PullRequest(Base):
    """What GitHub said last about a pull request."""
    __tablename__ = "pull_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(sa.ForeignKey("repositories.id"))
    number: Mapped[int]
    title: Mapped[str]
    author: Mapped[str | None]  # empty: the account was deleted on GitHub
    head_sha: Mapped[str]  # the last commit; differs from `Review.head_sha` after a new commit
    draft: Mapped[bool] = mapped_column(default=False)
    state: Mapped[PullRequestState] = mapped_column(one_of(PullRequestState, "state"), default=PullRequestState.OPEN)
    opened_at: Mapped[datetime]
    merged_at: Mapped[datetime | None]
    closed_at: Mapped[datetime | None]  # also set for a merged one, as GitHub does

    repository: Mapped[Repository] = relationship()

    __table_args__ = (sa.UniqueConstraint("repository_id", "number"),)


class ReviewState(StrEnum):
    WAITING = "waiting"  # also between two attempts
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Review(Base):
    """One review of one commit, with all its attempts. The rows `waiting` and `running` are the queue."""
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    pull_request_id: Mapped[int] = mapped_column(sa.ForeignKey("pull_requests.id"), index=True)
    head_sha: Mapped[str]
    state: Mapped[ReviewState] = mapped_column(one_of(ReviewState, "state"), default=ReviewState.WAITING)

    # The place in the queue: order by `requested_at` (nulls last), `queued_at`, `id`.
    queued_at: Mapped[datetime]  # when it came in; the lists of reviews use it too. A new attempt does not change it
    requested_at: Mapped[datetime | None]  # the last request of a team lead; empty: nobody asked
    not_before: Mapped[datetime | None]  # end of the quiet time or of the pause after a failed attempt
    attempt_count: Mapped[int] = mapped_column(default=0)  # since the last request; `attempts` holds all of them

    # The running attempt. A review that goes back to `waiting` has all of these empty.
    claimed_at: Mapped[datetime | None]  # a task has started the attempt: a second message does nothing
    heartbeat_at: Mapped[datetime | None]
    publishing_at: Mapped[datetime | None]  # the reviewer got `go`: too late to cancel
    cancel_requested_at: Mapped[datetime | None]  # the worker has to stop it, for `cancel_reason` or `cancelled_by`

    # True while the bot's status of the commit is `pending`. In a review that ended as `cancelled` it says that the
    # status `error` is still to be set, so a restart does not lose it.
    status_pending: Mapped[bool] = mapped_column(default=False)

    # The end.
    finished_at: Mapped[datetime | None]  # of `done`, `failed` and `cancelled`
    error: Mapped[str | None]  # of the last attempt when it failed
    cancelled_by: Mapped[str | None]  # the login. Only a cancel of a team lead has it, and only it blocks the commit
    cancel_reason: Mapped[str | None]  # of every other cancel, for example "A newer commit came"
    note: Mapped[str | None]  # "Only the base branch was merged in"

    # The result. Only a review that was published by this row has `published_at`; one with a `note` has only the `url`
    # of the earlier review.
    published_at: Mapped[datetime | None]
    url: Mapped[str | None]
    ready: Mapped[bool | None]  # the verdict: "ready" or "not ready"
    risk: Mapped[str | None]
    summary: Mapped[str | None]
    model: Mapped[str | None]
    duration_seconds: Mapped[float | None]

    pull_request: Mapped[PullRequest] = relationship()
    attempts: Mapped[list["Attempt"]] = relationship(order_by="Attempt.number", back_populates="review")
    findings: Mapped[list["Finding"]] = relationship(order_by="Finding.id")

    __table_args__ = (
        sa.Index("uq_reviews_waiting", "pull_request_id", unique=True, postgresql_where=sa.text("state = 'waiting'")),
        sa.Index("uq_reviews_running", "pull_request_id", unique=True, postgresql_where=sa.text("state = 'running'")),
        sa.Index(None, "queued_at"),
        sa.Index(None, "published_at"),
    )


class Attempt(Base):
    __tablename__ = "attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    review_id: Mapped[int] = mapped_column(sa.ForeignKey("reviews.id"))
    number: Mapped[int]  # 1, 2, 3... over the whole review: a request does not start it again
    started_at: Mapped[datetime]
    finished_at: Mapped[datetime | None]
    error: Mapped[str | None]

    review: Mapped[Review] = relationship(back_populates="attempts")
    steps: Mapped[list["Step"]] = relationship(order_by="Step.at")

    __table_args__ = (sa.UniqueConstraint("review_id", "number"),)


class StepName(StrEnum):
    """The steps after the start. The step `queued` is `Review.queued_at`, and `started` is `Attempt.started_at`."""
    CODE_READY = "code ready"
    REVIEWER_ASKED = "reviewer asked"
    REVIEWER_ANSWERED = "reviewer answered"
    PUBLISHED = "published"


class Step(Base):
    __tablename__ = "steps"

    attempt_id: Mapped[int] = mapped_column(sa.ForeignKey("attempts.id"), primary_key=True)
    name: Mapped[StepName] = mapped_column(one_of(StepName, "name"), primary_key=True)
    at: Mapped[datetime]


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[int] = mapped_column(primary_key=True)  # in the order of the reviewer
    review_id: Mapped[int] = mapped_column(sa.ForeignKey("reviews.id"), index=True)
    severity: Mapped[str]
    category: Mapped[str]
    confidence: Mapped[int]
    title: Mapped[str]
    text: Mapped[str]
    file: Mapped[str]
    line: Mapped[int]
    confirmed: Mapped[bool]  # False: the confidence was below `min_confidence` when the review ran


# The log and the technical data


class LogEntry(Base):
    __tablename__ = "log"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime]
    text: Mapped[str]  # without secrets: `mask_secrets`
    problem: Mapped[bool] = mapped_column(default=False)
    login: Mapped[str | None]  # only for an action of a team lead
    repository_id: Mapped[int | None] = mapped_column(sa.ForeignKey("repositories.id"))
    pull_request_number: Mapped[int | None]  # not a key: the product may not know the pull request

    repository: Mapped[Repository | None] = relationship()

    __table_args__ = (sa.Index(None, "at"), sa.Index(None, "repository_id", "at"))


class GithubEvent(Base):
    __tablename__ = "github_events"

    delivery_id: Mapped[str] = mapped_column(primary_key=True)  # the header `X-GitHub-Delivery`
    name: Mapped[str]  # the header `X-GitHub-Event`
    payload: Mapped[Any] = mapped_column(sa.JSON)  # not JSONB, which refuses some texts that GitHub can send
    received_at: Mapped[datetime]
    handled_at: Mapped[datetime | None]  # empty: still to be handled

    __table_args__ = (
        sa.Index("ix_github_events_unhandled", "received_at", postgresql_where=sa.text("handled_at IS NULL")),
    )


class WorkerHeartbeat(Base):
    """The last sign of life of the worker: at most one row, `session.merge(WorkerHeartbeat(id=1, at=clock()))`."""
    __tablename__ = "worker_heartbeat"

    id: Mapped[int] = mapped_column(sa.CheckConstraint("id = 1", name="one_row"), primary_key=True, autoincrement=False)
    at: Mapped[datetime]
