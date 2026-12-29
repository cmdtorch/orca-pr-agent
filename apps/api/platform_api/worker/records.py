"""What the worker reads and saves. Each function works in the transaction of `Worker.db`, which commits it, and gives
plain data. The caller has removed the secrets from the texts of errors and log entries: `clean`."""
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..db.models import (
    Attempt,
    CommonSetting,
    Finding,
    LogEntry,
    PullRequest,
    PullRequestState,
    Repository,
    RepositorySetting,
    Review,
    ReviewState,
    Step,
    StepName,
    WorkerHeartbeat,
)
from ..masking import mask_secrets
from ..queue import changes, limits
from ..settings import Settings

NO_SIGN_OF_LIFE = timedelta(minutes=2)
DRY_RUN = "Dry run: nothing was sent to GitHub"
# The tokens of a review, as a column of a statement that selects from `Review`. NULL when no attempt has a number.
REVIEW_TOKENS = (sa.select(sa.func.sum(Attempt.tokens)).where(Attempt.review_id == Review.id).correlate(Review)
                 .scalar_subquery())


def plain(text: str) -> str:
    """Without the characters that PostgreSQL refuses."""
    return text.replace("\0", "").encode(errors="replace").decode()


def clean(settings: Settings, text: str) -> str:
    """What the reviewer said, ready to be saved or shown: without the secrets and the path of the App key."""
    key = settings.github_app_key_file
    return plain(mask_secrets(text, *settings.secrets, str(key), str(key.resolve())))


def time_of(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None


# Settings of the team leads


def team_settings(session: Session, repository_id: int | None = None) -> dict[str, Any]:
    """The file of the team leads' values for bridge.py, for one repository or only the common ones."""
    common = {row.key: row.value for row in session.scalars(sa.select(CommonSetting))}
    if repository_id is None:
        return {"common": common}
    since = session.get_one(Repository, repository_id).installed_at.astimezone(UTC)
    rows = session.scalars(sa.select(RepositorySetting).filter_by(repository_id=repository_id))
    return {"common": common, "repository": {row.key: row.value for row in rows},
            "since": since.strftime("%Y-%m-%dT%H:%M:%SZ")}


# One attempt


@dataclass(frozen=True)
class Attempted:
    """A running attempt, as it was when it was read."""
    review_id: int
    attempt_id: int
    attempt_number: int  # over the whole review, for people
    count: int  # since the last request, for the reviewer
    head: str
    asked: bool
    repository_id: int
    repository: str
    number: int  # of the pull request
    team: dict[str, Any]
    publishing: bool  # the reviewer got `go`
    cancelled: bool  # a cancel waits
    app_removed: bool

    @property
    def is_last(self) -> bool:
        return self.count >= changes.MAX_ATTEMPTS


def start_attempt(session: Session, review_id: int, now: datetime) -> Attempted | None:
    return running_attempt(session, review_id) if changes.start_attempt(session, review_id, now) else None


def running_attempt(session: Session, review_id: int) -> Attempted | None:
    """The attempt of a review that runs, or None."""
    review = session.get(Review, review_id)
    if not review or review.state is not ReviewState.RUNNING or not review.claimed_at:
        return None
    pull_request, repository = review.pull_request, review.pull_request.repository
    attempt = review.attempts[-1]
    return Attempted(
        review_id, attempt.id, attempt.number, review.attempt_count, review.head_sha,
        review.requested_at is not None, repository.id, repository.name, pull_request.number,
        team_settings(session, repository.id), review.publishing_at is not None,
        review.cancel_requested_at is not None, repository.removed_at is not None)


def cancel_is_requested(session: Session, review_id: int) -> bool:
    return session.scalar(sa.select(Review.cancel_requested_at).where(Review.id == review_id)) is not None


def save_pull_request(session: Session, attempted: Attempted, pull: dict[str, Any], now: datetime) -> bool:
    """Saves what GitHub says at the start. True: it is open and has a newer commit, which is in the queue now."""
    changes.hold_repository(session, attempted.repository_id)
    pull_request = session.scalars(sa.select(PullRequest).filter_by(
        repository_id=attempted.repository_id, number=attempted.number)).one()
    pull_request.title, pull_request.author, pull_request.draft = plain(pull["title"]), pull["author"], pull["draft"]
    pull_request.state, pull_request.opened_at = PullRequestState(pull["state"].lower()), time_of(pull["created_at"])
    pull_request.merged_at, pull_request.closed_at = time_of(pull["merged_at"]), time_of(pull["closed_at"])
    return save_head(session, attempted, pull["head"], now) and pull_request.state is PullRequestState.OPEN


def save_head(session: Session, attempted: Attempted, head: str, now: datetime) -> bool:
    """The commit that the reviewer found. True: it is not the commit of the review."""
    if head == attempted.head:  # an event can have told a newer one in the meantime: it stays
        return False
    pull_request_id = session.scalar(sa.select(Review.pull_request_id).filter_by(id=attempted.review_id))
    changes.put_in(session, pull_request_id, head, now)
    return True


def save_step(session: Session, attempt_id: int, name: str, now: datetime) -> None:
    session.merge(Step(attempt_id=attempt_id, name=StepName(name), at=now))


def save_tokens(session: Session, attempt_id: int, tokens: int) -> None:
    session.execute(sa.update(Attempt).where(Attempt.id == attempt_id).values(tokens=tokens))


def set_status_pending(session: Session, review_id: int, pending: bool) -> None:
    """GitHub took a status of the review. It has replaced the text about a delay."""
    session.execute(sa.update(Review).where(Review.id == review_id).values(status_pending=pending, late_status=None))


@dataclass(frozen=True)
class Subject:
    """What a log entry is about, when it is not a review."""
    repository_id: int
    number: int | None = None  # of the pull request


def add_log(session: Session, now: datetime, text: str, problem: bool = False,
            about: "Attempted | Subject | None" = None) -> None:
    """`about`: the repository and the pull request that the entry belongs to."""
    session.add(LogEntry(at=now, text=text, problem=problem, repository_id=about and about.repository_id,
                         pull_request_number=about and about.number))


# The end of an attempt


def save_published(session: Session, review_id: int, found: dict[str, Any], now: datetime) -> None:
    """The review is on GitHub: `found` is the result of `run` or `recover`."""
    published_at = time_of(found["published_at"]) or now
    result = changes.Result(
        published_at=published_at, url=found["url"], ready=found["verdict"] == "ready", risk=found["risk"],
        summary=plain(found["summary"]), model=found["model"],
        duration_seconds=_duration(session, review_id, published_at))
    review = changes.finish_done(session, review_id, now, result, head_sha=found["head"])
    session.add_all(Finding(
        review_id=review.id, severity=item["severity"], category=item["category"],
        confidence=10 if item["confidence"] is None else item["confidence"], confirmed=item["confirmed"],
        title=plain(item["title"]), text=plain(item["text"]), file=plain(item["file"]), line=item["line"],
    ) for item in found["findings"])


def _duration(session: Session, review_id: int, published_at: datetime) -> float | None:
    """From the start of the attempt that published the review. A later attempt can have found it."""
    starts = [attempt.started_at for attempt in session.get_one(Review, review_id).attempts]
    start = max((at for at in starts if at <= published_at), default=None)
    return (published_at - start).total_seconds() if start else None


def is_new_review(session: Session, review_id: int, found: dict[str, Any]) -> bool:
    """Whether `recover` found the review of this row, and not an earlier review of the pull request."""
    review = session.get_one(Review, review_id)
    known = sa.exists().where(Review.pull_request_id == review.pull_request_id, Review.url == found["url"])
    return found["head"] == review.head_sha and not session.scalar(sa.select(known))


def save_unpublished(session: Session, attempted: Attempted, found: dict[str, Any], now: datetime) -> None:
    """The reviewer ended well, and nothing new is on GitHub."""
    if found["outcome"] in ("skipped", "closed"):
        reason = changes.SKIP_RULE if found["outcome"] == "skipped" else changes.PULL_REQUEST_CLOSED
        save_cancelled(session, attempted, now, reason)
        return
    note = found.get("note") or DRY_RUN
    changes.finish_done(session, attempted.review_id, now, changes.Result(url=found.get("url"), note=note),
                        head_sha=found["head"])


def save_cancelled(session: Session, attempted: Attempted, now: datetime, reason: str | None = None) -> None:
    review = changes.finish_cancelled(session, attempted.review_id, now, reason=reason)
    if review.cancel_reason:
        add_log(session, now, f"The review was cancelled: {review.cancel_reason}", about=attempted)


def would_fail(session: Session, review_id: int, now: datetime) -> bool:
    """Whether a failure of the attempt would end the review as `failed`. It changes nothing."""
    state = changes.fail_attempt(session, review_id, now, error="").state
    session.rollback()
    return state is ReviewState.FAILED


def save_failed(session: Session, attempted: Attempted, now: datetime, error: str, pause: timedelta | None) -> None:
    changes.fail_attempt(session, attempted.review_id, now, error=error, pause=pause)
    add_log(session, now, f"Attempt {attempted.attempt_number} of the review failed: {error}", True, attempted)


def save_refused(session: Session, attempted: Attempted, now: datetime, limit: str | None,
                 resets_at: str | None) -> None:
    """The model refused the attempt because of a limit. The queue is held in the same transaction in which the review
    goes back, so nothing can start it in between."""
    changes.refuse_attempt(session, attempted.review_id, now)
    limits.save_refusal(session, now, limit, time_of(resets_at))
    text = f"Attempt {attempted.attempt_number} of the review failed: {changes.LIMIT_USED_UP}"
    add_log(session, now, text, True, attempted)


# The loop


def interrupted(session: Session) -> list[int]:
    """At the start of the worker nothing can run, so every started attempt was interrupted. A review that no task has
    started yet stays: `dispatch` sends it again."""
    return list(session.scalars(sa.select(Review.id).where(
        Review.state == ReviewState.RUNNING, Review.claimed_at.is_not(None)).order_by(Review.id)))


def without_sign_of_life(session: Session, now: datetime) -> list[int]:
    return list(session.scalars(sa.select(Review.id).where(
        Review.state == ReviewState.RUNNING, Review.claimed_at.is_not(None),
        Review.heartbeat_at < now - NO_SIGN_OF_LIFE).order_by(Review.id)))


def is_alive(last_sign_of_life: datetime | None, now: datetime) -> bool:
    """Whether the worker works, as its row `WorkerHeartbeat` says. None: it has never started."""
    return last_sign_of_life is not None and now - last_sign_of_life < NO_SIGN_OF_LIFE


def beat(session: Session, now: datetime, active: list[int], max_parallel: int | None) -> None:
    """`max_parallel` None: the worker does not know it yet, and the last known number stays."""
    values = {"at": now} | ({} if max_parallel is None else {"max_parallel": max_parallel})
    session.execute(insert(WorkerHeartbeat).values(id=1, **values)  # two signs can come at the same time
                    .on_conflict_do_update(index_elements=[WorkerHeartbeat.id], set_=values))
    session.commit()  # the reviews can be locked for a moment
    session.execute(sa.update(Review).where(Review.id.in_(active), Review.state == ReviewState.RUNNING)
                    .values(heartbeat_at=now))


def something_can_start(session: Session, now: datetime) -> bool:
    can_start = sa.and_(Review.state == ReviewState.RUNNING, Review.claimed_at.is_(None))
    if not limits.hold_of(session, now):
        can_start |= sa.and_(Review.state == ReviewState.WAITING,
                             sa.or_(Review.not_before.is_(None), Review.not_before <= now))
    return session.scalar(sa.select(sa.exists().where(can_start)))
