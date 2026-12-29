"""Starts the waiting reviews that are allowed to run."""
from datetime import datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session

from ..db.models import PullRequest, Repository, Review, ReviewState
from .limits import hold_of

LOCK = 7_202_602  # an advisory lock of PostgreSQL: only one `dispatch` counts and starts at one time
SEND_AGAIN_AFTER = timedelta(seconds=30)


def dispatch(session: Session, now: datetime, max_parallel: int) -> list[int]:
    """Sets the next reviews to `running` and gives the ids of the reviews for which the caller sends `run_review(id)`
    after its commit.

    The ids also hold each running review that no task has started 30 seconds after its last message: the message was
    lost. A second message is harmless, because `start_attempt` starts a review only once.

    While a limit of the subscription is used up it starts nothing. A lost message still goes out again: `start_attempt`
    puts its review back.

    A review that another transaction changes at this moment is left out. The `dispatch` after that change takes it.
    """
    session.execute(sa.select(sa.func.pg_advisory_xact_lock(LOCK)))
    lost = session.scalars(
        sa.select(Review).where(Review.state == ReviewState.RUNNING, Review.claimed_at.is_(None),
                                Review.heartbeat_at <= now - SEND_AGAIN_AFTER)
        .order_by(Review.id).with_for_update(skip_locked=True).execution_options(populate_existing=True)).all()
    for review in lost:
        review.heartbeat_at = now
    if hold_of(session, now):
        session.flush()
        return [review.id for review in lost]
    started = []
    busy = list(session.scalars(sa.select(PullRequest.repository_id).select_from(Review).join(Review.pull_request)
                                .where(Review.state == ReviewState.RUNNING)))  # one for each running review
    for review, repository_id in _allowed(session, now):
        if len(busy) >= max_parallel:
            break
        if repository_id not in busy:
            busy.append(repository_id)
            started.append(review)
            _start(session, review, now)
    session.flush()
    return [review.id for review in [*lost, *started]]


def _allowed(session: Session, now: datetime) -> list[sa.Row[tuple[Review, int]]]:
    """The waiting reviews that may start now, in their order, each with its repository. It never waits for a lock: a
    review that is locked with its pull request is just being changed."""
    return session.execute(
        sa.select(Review, PullRequest.repository_id).join(Review.pull_request).join(PullRequest.repository)
        .where(Review.state == ReviewState.WAITING, sa.or_(Review.not_before.is_(None), Review.not_before <= now),
               Repository.is_on, Repository.removed_at.is_(None))
        .order_by(Review.requested_at.asc().nulls_last(), Review.queued_at, Review.id)
        .with_for_update(of=[Review, PullRequest], skip_locked=True)
        .execution_options(populate_existing=True)).all()


def _start(session: Session, review: Review, now: datetime) -> None:
    review.state = ReviewState.RUNNING
    review.not_before = None  # from now on it belongs to a commit that comes during the review
    review.heartbeat_at = now  # until the task starts: the time of the last message
    # An earlier review of this commit can still wait for its status `error`. The status now belongs to this review.
    taken_over = session.execute(sa.update(Review).values(status_pending=False).where(
        Review.pull_request_id == review.pull_request_id, Review.head_sha == review.head_sha,
        Review.state == ReviewState.CANCELLED, Review.status_pending))
    if taken_over.rowcount:
        review.status_pending = True
