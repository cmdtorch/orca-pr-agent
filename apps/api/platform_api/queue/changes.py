"""The changes of the queue, apart from the start of reviews in `dispatch`.

Every function locks the repository (shared), then the pull request, and reads the reviews only after that. So two
events, or an event and the end of a review, come one after the other, and the unique indexes are never hit. A caller
that changes the row of a pull request in the same transaction calls `hold_repository` first, to keep this order. A
caller changes no row of `reviews` in the same transaction before the call: two transactions could wait for each other.
"""
from collections.abc import Iterable
from dataclasses import dataclass, fields
from datetime import datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session

from ..db.models import Attempt, PullRequest, PullRequestState, Repository, Review, ReviewState
from .limits import hold_of

FRONT_LOCK = 7_202_604  # an advisory lock of PostgreSQL: two reviews never get the same place at the front
MAX_ATTEMPTS = 3
RETRY_PAUSE = timedelta(minutes=5)
LIMIT_USED_UP = "The limit of the subscription is used up"

NEWER_COMMIT = "A newer commit came"
PULL_REQUEST_CLOSED = "The pull request was closed"
SKIP_RULE = "A skip rule covers the pull request"
REPOSITORY_OFF = "The repository was turned off"
REPOSITORY_REMOVED = "The repository was removed"


class QueueError(Exception):
    """The change is not possible. The text is for the team lead."""


class NotFound(QueueError):
    """The repository, the pull request or the review does not exist: 404."""


class Refused(QueueError):
    """The state does not allow the change: 409."""


@dataclass(frozen=True)
class FoundCommit:
    pull_request_id: int
    head_sha: str
    not_before: datetime | None = None  # the end of the quiet time


@dataclass(frozen=True)
class Result:
    """The columns of `Review` that a successful attempt sets. Without `published_at` nothing was published."""
    published_at: datetime | None = None
    url: str | None = None
    ready: bool | None = None
    risk: str | None = None
    summary: str | None = None
    model: str | None = None
    duration_seconds: float | None = None
    note: str | None = None


@dataclass(frozen=True)
class Asked:
    review: Review
    created: bool  # True: a new review (202). False: the pull request was in the queue already (200)


@dataclass(frozen=True)
class _Request:
    """The request of a team lead. It moves on to the review of a newer commit."""
    at: datetime
    login: str | None  # None: it was made before the product saved who asked


# Commits and requests


def put_in(session: Session, pull_request_id: int, head_sha: str, now: datetime, *,
           not_before: datetime | None = None, selected: bool = True) -> Review | None:
    """A commit of a pull request was reported or found. Gives its waiting review, or None when nothing waits after it.

    It saves `PullRequest.head_sha`, so the caller must not change this column of a known pull request itself. The
    caller saves the state and the other data before.

    - The commit waits already: nothing changes, the quiet time included.
    - An earlier commit waits: it ends as cancelled and the new one takes its place. A request of a team lead stays.
    - A review runs: the new commit gets its waiting review when the running one ends.
    - The commit is reviewed, failed three times or was cancelled by a team lead; the pull request is not open; or the
      repository is off or removed: no new review.

    `not_before` is the end of the quiet time. `selected=False` says that a skip rule covers the pull request: then
    only a request of a team lead moves on to the new commit.
    """
    pull_request = _lock_pull_request(session, pull_request_id)
    is_new = head_sha != pull_request.head_sha
    pull_request.head_sha = head_sha
    review = _in_queue(session, pull_request)
    if review and review.state is ReviewState.RUNNING:
        if is_new:
            review.not_before = not_before  # kept here for the review that follows
        return None
    if _reason_not_to_wait(pull_request):
        return None
    if review and review.head_sha == head_sha:
        return review
    request = _request_of(review) if review else None
    if not selected and not request:
        return None
    if review:
        _end(session, review, ReviewState.CANCELLED, now, reason=NEWER_COMMIT)
    return _add_selected(session, pull_request, now, not_before, request)


def put_in_all(session: Session, repository_id: int, found: Iterable[FoundCommit], now: datetime) -> list[Review]:
    """`put_in` for the pull requests that one run of the timer selected in one repository, the lowest number first.
    Gives the waiting reviews. Commit after each repository: a transaction holds the locks of one repository only."""
    hold_repository(session, repository_id)
    commits = {commit.pull_request_id: commit for commit in found}
    ids = session.scalars(sa.select(PullRequest.id).where(PullRequest.id.in_(commits)).order_by(PullRequest.number))
    reviews = [put_in(session, id, commits[id].head_sha, now, not_before=commits[id].not_before) for id in ids.all()]
    return [review for review in reviews if review]


def request_review(session: Session, pull_request_id: int, now: datetime, *, login: str) -> Asked:
    """The team lead `login` asks for a review of the last commit. A review that waits already goes to its place among
    the requests, without the rest of its pause and with a fresh count of attempts.

    Raises NotFound, or Refused when the repository is off, the pull request is not open or its review runs.
    """
    pull_request = _lock_pull_request(session, pull_request_id)
    if pull_request.repository.removed_at:
        raise NotFound("The repository does not exist")
    if not pull_request.repository.is_on:
        raise Refused("The repository is off")
    if pull_request.state is not PullRequestState.OPEN:
        raise Refused("The pull request is not open")
    review = _in_queue(session, pull_request)
    if review and review.state is ReviewState.RUNNING:
        raise Refused("A review of this pull request is running")
    if review and review.head_sha == pull_request.head_sha:
        review.requested_at, review.requested_by, review.not_before, review.attempt_count = now, login, None, 0
        session.flush()
        return Asked(review, created=False)
    if review:
        _end(session, review, ReviewState.CANCELLED, now, reason=NEWER_COMMIT)
    return Asked(_add(session, pull_request, now, request=_Request(now, login)), created=review is None)


def repeat_review(session: Session, review_id: int, now: datetime, *, login: str) -> Asked:
    """A team lead repeats a finished review: the same as `request_review` for its pull request, with the same errors.
    Raises also NotFound for an unknown review, and Refused when this review waits or runs."""
    review = _lock_review(session, review_id)
    if review.state in (ReviewState.WAITING, ReviewState.RUNNING):
        raise Refused("The review is not finished")
    return request_review(session, review.pull_request_id, now, login=login)


def move_to_front(session: Session, review_id: int, now: datetime, *, login: str) -> Review:
    """A team lead puts a waiting review before all other waiting ones, without the rest of its pause. It counts as
    asked for by this team lead from now on, and keeps its count of attempts. Raises NotFound, or Refused when the
    review does not wait."""
    review = _lock_review(session, review_id)
    if review.state is not ReviewState.WAITING:
        raise Refused("The review does not wait")
    session.execute(sa.select(sa.func.pg_advisory_xact_lock(FRONT_LOCK)))  # the last lock, so nobody waits in a circle
    first = session.scalar(sa.select(sa.func.min(Review.requested_at)).where(Review.state == ReviewState.WAITING))
    review.requested_at = first - timedelta(microseconds=1) if first else now
    review.requested_by, review.not_before = login, None
    session.flush()
    return review


# Cancel


def cancel(session: Session, review_id: int, now: datetime, *, login: str) -> Review:
    """A team lead cancels a review. The state of the result is `cancelled`, or `running` when the worker still has to
    stop it. Raises NotFound, or Refused when the review is finished or gets published."""
    review = _lock_review(session, review_id)
    if review.state is ReviewState.WAITING:
        _end(session, review, ReviewState.CANCELLED, now, login=login)
    elif review.state is not ReviewState.RUNNING:
        raise Refused("The review is finished")
    elif review.publishing_at:
        raise Refused("The review is published already")
    elif not review.cancel_requested_at:
        review.cancel_requested_at, review.cancelled_by = now, login
        session.flush()
    return review


def cancel_waiting(session: Session, pull_request_id: int, now: datetime, *, reason: str) -> Review | None:
    """The system ends the waiting review of a pull request, for example with PULL_REQUEST_CLOSED. Gives this review. A
    running review goes on. The caller saves the new state of the pull request before."""
    review = _in_queue(session, _lock_pull_request(session, pull_request_id))
    if not review or review.state is ReviewState.RUNNING:
        return None
    _end(session, review, ReviewState.CANCELLED, now, reason=reason)
    return review


# A running review


def start_attempt(session: Session, review_id: int, now: datetime) -> Attempt | None:
    """The task `run_review` takes a review that `dispatch` started. Gives the new attempt, or None when there is
    nothing to do: another message was first, or the review was cancelled. The attempt counts from now on.

    A limit can be used up since the `dispatch`, also when the server was off in between: then the review goes back to
    its place, without an attempt."""
    review = _lock_review(session, review_id)
    if review.state is not ReviewState.RUNNING or review.claimed_at:
        return None
    if review.cancel_requested_at:
        _cancel_running(session, review, now)
        return None
    if hold_of(session, now):
        _wait_again(session, review, now)
        return None
    review.claimed_at = review.heartbeat_at = now
    review.attempt_count += 1
    attempt = Attempt(number=len(review.attempts) + 1, started_at=now)
    review.attempts.append(attempt)
    session.flush()
    return attempt


def mark_publishing(session: Session, review_id: int, now: datetime) -> bool:
    """The reviewer wants to publish. True: answer `go`, from now on nobody can cancel. False: answer `stop`."""
    review = _lock_review(session, review_id)
    if review.state is not ReviewState.RUNNING or review.cancel_requested_at:
        return False
    review.publishing_at = now
    session.flush()
    return True


def finish_done(session: Session, review_id: int, now: datetime, result: Result, *,
                head_sha: str | None = None) -> Review:
    """The attempt succeeded: saves the result. The caller adds the findings after it, in the same transaction.
    `head_sha` is the commit that the reviewer read, when it can differ from the commit of the review.

    A review that published nothing and that a cancel reached ends as `cancelled`, without the result. Raises Refused
    when the review does not run.
    """
    review = _lock_running(session, review_id)
    if review.cancel_requested_at and not result.published_at:
        return _cancel_running(session, review, now)
    for column in fields(result):
        setattr(review, column.name, getattr(result, column.name))
    expected, review.head_sha = review.head_sha, head_sha or review.head_sha
    review.cancel_requested_at = review.cancelled_by = review.cancel_reason = review.error = None
    review.status_pending = False
    _end(session, review, ReviewState.DONE, now)
    if review.pull_request.head_sha != expected:  # else the product does not know yet what the reviewer read
        _follow(session, review, now)
    return review


def fail_attempt(session: Session, review_id: int, now: datetime, *, error: str,
                 pause: timedelta | None = RETRY_PAUSE) -> Review:
    """The attempt failed with `error`, a text without secrets. Look at the state of the result:

    - `waiting`: attempts are left, the next one starts after `pause`.
    - `failed`: this was the third attempt.
    - `cancelled`: a cancel or a newer commit came, or nothing would start the review again.

    Raises Refused when the review does not run.
    """
    review = _lock_running(session, review_id)
    review.error = error
    is_current = not review.cancel_requested_at and review.pull_request.head_sha == review.head_sha
    if is_current and review.attempt_count >= MAX_ATTEMPTS:
        _end(session, review, ReviewState.FAILED, now, error=error)
        return review
    return _wait_again(session, review, now, error, pause)


def refuse_attempt(session: Session, review_id: int, now: datetime) -> Review:
    """The model refused the attempt because a limit is used up. The attempt does not count, and the review waits at its
    earlier place without a pause; `dispatch` holds it. It ends as `cancelled` in the cases of `fail_attempt`. The
    caller saves the limit in the same transaction. Raises Refused when the review does not run."""
    review = _lock_running(session, review_id)
    review.error = LIMIT_USED_UP
    review.attempt_count -= 1
    return _wait_again(session, review, now, LIMIT_USED_UP)


def finish_cancelled(session: Session, review_id: int, now: datetime, *, reason: str | None = None) -> Review:
    """The worker has stopped a review with `cancel_requested_at`, or ends one itself for `reason`, for example with
    SKIP_RULE. A cancel that came before stays the cause. Raises Refused when the review does not run."""
    review = _lock_running(session, review_id)
    if not review.cancel_requested_at and not reason:
        raise ValueError("Nobody asked for the cancel, so it needs a reason")
    return _cancel_running(session, review, now, reason=reason)


# Repositories


def hold_repository(session: Session, repository_id: int) -> Repository:
    """Keeps a repository as it is until the end of the transaction. Raises NotFound. Call it first in a transaction
    that changes a pull request and then the queue, and do not change the repository in the same transaction."""
    return _lock_repository(session, repository_id, shared=True)


def turn_off_repository(session: Session, repository_id: int, now: datetime) -> list[Review]:
    """Sets `is_on` to False and ends the waiting reviews, which it gives. A running review goes on. Raises NotFound."""
    repository = _lock_repository(session, repository_id)
    repository.is_on = False
    waiting = [review for review in _queue_of(session, repository) if review.state is ReviewState.WAITING]
    for review in waiting:
        _end(session, review, ReviewState.CANCELLED, now, reason=REPOSITORY_OFF)
    return waiting


def remove_repository(session: Session, repository_id: int, now: datetime) -> list[Review]:
    """The App was removed: sets `removed_at`, ends the waiting reviews and asks the worker to stop the running one,
    except when it gets published already. Gives the ended reviews. Raises NotFound."""
    repository = _lock_repository(session, repository_id)
    repository.removed_at = now
    ended = []
    for review in _queue_of(session, repository):
        if review.state is ReviewState.WAITING:
            _end(session, review, ReviewState.CANCELLED, now, reason=REPOSITORY_REMOVED)
            ended.append(review)
        elif not review.publishing_at and not review.cancel_requested_at:
            review.cancel_requested_at, review.cancel_reason = now, REPOSITORY_REMOVED
    of_repository = sa.select(PullRequest.id).where(PullRequest.repository_id == repository.id)
    session.execute(sa.update(Review).values(status_pending=False).where(  # it gets no status any more
        Review.pull_request_id.in_(of_repository), Review.state == ReviewState.CANCELLED, Review.status_pending))
    session.flush()
    return ended


# Locks. The order is always repository, pull request, review. Each read after a lock is a new statement that replaces
# what the session knew before, so it sees what the transaction before has committed.


def _lock_repository(session: Session, repository_id: int, shared: bool = False) -> Repository:
    lock = {"read": True} if shared else {"key_share": True}
    repository = session.scalar(sa.select(Repository).where(Repository.id == repository_id).with_for_update(**lock)
                                .execution_options(populate_existing=True))
    if not repository:
        raise NotFound("The repository does not exist")
    return repository


def _lock_pull_request(session: Session, pull_request_id: int) -> PullRequest:
    repository_id = session.scalar(sa.select(PullRequest.repository_id).where(PullRequest.id == pull_request_id))
    if repository_id is None:
        raise NotFound("The pull request does not exist")
    hold_repository(session, repository_id)
    return session.scalars(sa.select(PullRequest).where(PullRequest.id == pull_request_id).with_for_update()
                           .execution_options(populate_existing=True)).one()


def _lock_review(session: Session, review_id: int) -> Review:
    pull_request_id = session.scalar(sa.select(Review.pull_request_id).where(Review.id == review_id))
    if pull_request_id is None:
        raise NotFound("The review does not exist")
    _lock_pull_request(session, pull_request_id)
    return session.scalars(sa.select(Review).where(Review.id == review_id)
                           .execution_options(populate_existing=True)).one()


def _lock_running(session: Session, review_id: int) -> Review:
    review = _lock_review(session, review_id)
    if review.state is not ReviewState.RUNNING:
        raise Refused("The review is not running")
    return review


def _in_queue(session: Session, pull_request: PullRequest) -> Review | None:
    """The waiting or running review of a locked pull request. There is never more than one."""
    return session.scalars(sa.select(Review).where(
        Review.pull_request_id == pull_request.id, Review.state.in_([ReviewState.WAITING, ReviewState.RUNNING]),
    ).execution_options(populate_existing=True)).one_or_none()


def _queue_of(session: Session, repository: Repository) -> list[Review]:
    """The waiting and running reviews of a repository that is locked, so that no new one comes. Locks them."""
    ids = session.scalars(
        sa.select(PullRequest.id).join(Review, Review.pull_request_id == PullRequest.id)
        .where(PullRequest.repository_id == repository.id,
               Review.state.in_([ReviewState.WAITING, ReviewState.RUNNING]))
        .order_by(PullRequest.id)).all()
    session.execute(sa.select(PullRequest.id).where(PullRequest.id.in_(ids)).order_by(PullRequest.id).with_for_update())
    pull_requests = session.scalars(sa.select(PullRequest).where(PullRequest.id.in_(ids)).order_by(PullRequest.id)
                                    .execution_options(populate_existing=True)).all()
    return [review for pull_request in pull_requests if (review := _in_queue(session, pull_request))]


# Rules and rows. The pull request is locked here.


def _reason_not_to_wait(pull_request: PullRequest) -> str | None:
    """Why nothing would start a waiting review of this pull request."""
    if pull_request.repository.removed_at:
        return REPOSITORY_REMOVED
    if not pull_request.repository.is_on:
        return REPOSITORY_OFF
    if pull_request.state is not PullRequestState.OPEN:
        return PULL_REQUEST_CLOSED
    return None


def _add(session: Session, pull_request: PullRequest, now: datetime, not_before: datetime | None = None,
         request: _Request | None = None) -> Review:
    review = Review(pull_request=pull_request, head_sha=pull_request.head_sha, queued_at=now, not_before=not_before,
                    requested_at=request.at if request else None, requested_by=request.login if request else None)
    session.add(review)
    session.flush()
    return review


def _add_selected(session: Session, pull_request: PullRequest, now: datetime, not_before: datetime | None,
                  request: _Request | None) -> Review | None:
    """A waiting review of the last commit, except when nobody asked for it and the commit is settled."""
    if not request and _is_settled(session, pull_request):
        return None
    return _add(session, pull_request, now, not_before, request)


def _request_of(review: Review) -> _Request | None:
    return _Request(review.requested_at, review.requested_by) if review.requested_at else None


def _is_settled(session: Session, pull_request: PullRequest) -> bool:
    """Whether the last commit was cancelled by a team lead, is the last reviewed one, or is the last tried one and
    failed three times. The reviewer knows the last two as well, but its answer can be older than the end of a review.
    """
    ended = session.scalars(sa.select(Review).where(Review.pull_request_id == pull_request.id)
                            .order_by(Review.id.desc())).all()
    of_commit = next((review for review in ended if review.head_sha == pull_request.head_sha), None)
    done = next((review for review in ended if review.state is ReviewState.DONE), None)
    tried = next((review for review in ended if review.attempt_count or review.state is ReviewState.FAILED), None)
    return bool(of_commit and (of_commit.cancelled_by or of_commit is done
                               or of_commit is tried and of_commit.state is ReviewState.FAILED))


def _follow(session: Session, review: Review, now: datetime, request: _Request | None = None) -> None:
    """After the end of a running review: a waiting review of the commit that came in the meantime, if there is one."""
    pull_request = review.pull_request
    if pull_request.head_sha != review.head_sha and not _reason_not_to_wait(pull_request):
        _add_selected(session, pull_request, now, review.not_before, request)


def _wait_again(session: Session, review: Review, now: datetime, error: str | None = None,
                pause: timedelta | None = None) -> Review:
    """Puts a running review back to its place in the queue. It ends as cancelled instead when a cancel or a newer
    commit came, or when nothing would start it again."""
    if review.cancel_requested_at:
        return _cancel_running(session, review, now, error=error)
    if review.pull_request.head_sha != review.head_sha:
        return _cancel_running(session, review, now, reason=NEWER_COMMIT, error=error)
    if reason := _reason_not_to_wait(review.pull_request):
        _end(session, review, ReviewState.CANCELLED, now, reason=reason, error=error)
        return review
    _end_attempt(review, now, error)
    review.state = ReviewState.WAITING
    review.not_before = now + pause if pause else None
    review.claimed_at = review.heartbeat_at = review.publishing_at = None
    session.flush()
    return review


def _cancel_running(session: Session, review: Review, now: datetime, reason: str | None = None,
                    error: str | None = None) -> Review:
    """Ends a running review as cancelled. The cause of an earlier cancel stays. A request of a team lead that was not
    fulfilled moves on to the newer commit."""
    if review.cancel_requested_at:
        reason = review.cancel_reason
    _end(session, review, ReviewState.CANCELLED, now, reason=reason, login=review.cancelled_by, error=error)
    _follow(session, review, now, None if review.cancelled_by else _request_of(review))
    return review


def _end(session: Session, review: Review, state: ReviewState, now: datetime, *, reason: str | None = None,
         login: str | None = None, error: str | None = None) -> None:
    _end_attempt(review, now, error)
    review.state, review.finished_at, review.cancel_reason, review.cancelled_by = state, now, reason, login
    if state is ReviewState.CANCELLED and review.pull_request.repository.removed_at:
        review.status_pending = False  # a repository without the App gets no status
    session.flush()  # before a new row of the same pull request comes


def _end_attempt(review: Review, now: datetime, error: str | None) -> None:
    if review.attempts and not review.attempts[-1].finished_at:
        review.attempts[-1].finished_at, review.attempts[-1].error = now, error
