"""The routes of the queue. A review of a pull request is asked for by the name of the repository in the body, because
the name holds a slash."""
import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import contains_eager

from ..clock import Clock
from ..db.models import LogEntry, PullRequest, Review, ReviewState
from ..queue import changes
from ..queue.changes import Asked, NotFound, Refused
from ..settings import Settings
from ..triggers import repositories
from ..triggers.pull_requests import fetch_pull_request
from ..web import ApiError, ClockOfServer, DbSession, SettingsOfServer, SignedIn, no_answer
from ..worker.bridge import Bridge, BridgeError
from ..worker.broker import wake_worker

router = APIRouter(prefix="/api/v1")

FAILED_FOR = timedelta(days=7)  # how long the queue shows a failed review
BIGGEST_NUMBER = 2 ** 31 - 1  # of a column `integer`: PostgreSQL refuses to compare a bigger one


def _review_id(review_id: int) -> int:
    if not 0 < review_id <= BIGGEST_NUMBER:
        raise ApiError(404, "The review does not exist")
    return review_id


ReviewId = Annotated[int, Depends(_review_id)]  # for a path with `{review_id}`


class WantedReview(BaseModel):
    repository: str  # "owner/name"
    number: int  # of the pull request


class QueueEntry(BaseModel):
    id: int  # of the review
    repository: str
    number: int
    title: str
    state: ReviewState
    attempts: int  # since the last request of a team lead
    queued_at: datetime
    error: str | None  # of the last attempt
    cancelled_by: str | None  # in a running review: the worker is stopping it


def queue_entry(review: Review) -> QueueEntry:
    pull_request = review.pull_request
    return QueueEntry(
        id=review.id, repository=pull_request.repository.name, number=pull_request.number, title=pull_request.title,
        state=review.state, attempts=review.attempt_count, queued_at=review.queued_at, error=review.error,
        cancelled_by=review.cancelled_by)


@router.get("/queue")
def list_queue(session: DbSession, clock: ClockOfServer) -> list[QueueEntry]:
    """Running, then waiting in the order in which they start, then failed in the last 7 days, the newest first."""
    is_failed = Review.state == ReviewState.FAILED
    reviews = session.scalars(
        sa.select(Review).join(Review.pull_request).join(PullRequest.repository)
        .options(contains_eager(Review.pull_request).contains_eager(PullRequest.repository))
        .where(sa.or_(Review.state.in_([ReviewState.RUNNING, ReviewState.WAITING]),
                      sa.and_(is_failed, Review.finished_at >= clock() - FAILED_FOR)))
        .order_by(sa.case((Review.state == ReviewState.RUNNING, 0), (Review.state == ReviewState.WAITING, 1), else_=2),
                  sa.case((is_failed, Review.finished_at)).desc(),
                  Review.requested_at.asc().nulls_last(), Review.queued_at, Review.id))
    return [queue_entry(review) for review in reviews]


@router.post("/reviews", status_code=202, responses={200: {"model": QueueEntry, "description": "It waited already"}})
def ask_for_review(body: WantedReview, request: Request, response: Response, session: DbSession, clock: ClockOfServer,
                   settings: SettingsOfServer, me: SignedIn) -> QueueEntry:
    pull_request_id = _fetch(request, session, clock, settings, body.repository, body.number)
    return _put_first(changes.request_review, pull_request_id, "A review was requested",
                      response, session, clock, settings, me)


@router.post("/reviews/{review_id}/repeat", status_code=202,
             responses={200: {"model": QueueEntry, "description": "A newer review waited already"}})
def repeat_review(review_id: ReviewId, request: Request, response: Response, session: DbSession, clock: ClockOfServer,
                  settings: SettingsOfServer, me: SignedIn) -> QueueEntry:
    review = session.get(Review, review_id)
    if not review:
        raise ApiError(404, "The review does not exist")
    if review.state in (ReviewState.WAITING, ReviewState.RUNNING):
        raise ApiError(409, "The review is not finished")  # before GitHub is asked
    pull_request = review.pull_request
    _fetch(request, session, clock, settings, pull_request.repository.name, pull_request.number)
    return _put_first(changes.repeat_review, review_id, "The review was repeated",
                      response, session, clock, settings, me)


@router.post("/reviews/{review_id}/cancel",
             responses={202: {"model": QueueEntry, "description": "The worker is stopping the review"}})
def cancel_review(review_id: ReviewId, response: Response, session: DbSession, clock: ClockOfServer,
                  settings: SettingsOfServer, me: SignedIn) -> QueueEntry:
    review = _change(changes.cancel, session, review_id, clock(), login=me.login)
    response.status_code = 200 if review.state is ReviewState.CANCELLED else 202
    entry = _save(session, clock, me, review, "The review was cancelled")
    wake_worker(settings)
    return entry


def _fetch(request: Request, session: DbSession, clock: Clock, settings: Settings, name: str, number: int) -> int:
    """Saves what GitHub says now about a pull request, and gives its id. What needs no answer of GitHub is checked
    first."""
    id, is_on = repositories.installed(session).get(name, (None, False))
    session.rollback()  # no transaction stays open while GitHub answers
    if id is None:
        raise ApiError(404, "The repository does not exist")
    if not is_on:
        raise ApiError(409, "The repository is off")
    if not 0 < number <= BIGGEST_NUMBER:
        raise ApiError(404, "The pull request does not exist")
    bridge = Bridge(settings)
    try:
        if repositories.is_skipped(name, asyncio.run(repositories.read_skip_repos(bridge))):
            raise ApiError(409, "The repository is off")
        return fetch_pull_request(request.app.state.engine, bridge, clock, id, number)
    except BridgeError as error:
        if error.code == "not_found":
            raise ApiError(404, "The pull request does not exist") from None
        raise no_answer(settings, "The pull request was not read", error) from None


def _put_first(change: Callable[..., Asked], id: int, text: str, response: Response, session: DbSession, clock: Clock,
               settings: Settings, me: SignedIn) -> QueueEntry:
    try:
        asked = _change(change, session, id, clock())
        response.status_code = 202 if asked.created else 200
        return _save(session, clock, me, asked.review, text)
    finally:
        wake_worker(settings)  # also after a refusal: `_fetch` ends the waiting review of a closed pull request


def _change[Result](change: Callable[..., Result], *args: object, **options: object) -> Result:
    try:
        return change(*args, **options)
    except NotFound as error:
        raise ApiError(404, str(error)) from None
    except Refused as error:
        raise ApiError(409, str(error)) from None


def _save(session: DbSession, clock: Clock, me: SignedIn, review: Review, text: str) -> QueueEntry:
    """Saves the action together with its log entry. The answer shows the review as the action left it: after the commit
    the worker can start it at once."""
    entry, pull_request = queue_entry(review), review.pull_request
    session.add(LogEntry(at=clock(), login=me.login, text=text, repository_id=pull_request.repository_id,
                         pull_request_number=pull_request.number))
    session.commit()
    return entry
