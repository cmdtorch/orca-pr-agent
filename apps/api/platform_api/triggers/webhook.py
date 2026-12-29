"""`POST /webhooks/github`: takes an event of GitHub, checks its signature and saves it. The worker does the rest."""
import hashlib
import hmac
import json
import logging
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import anyio
import sqlalchemy as sa
from fastapi import APIRouter, Request, Response
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from ..access.control import WEBHOOK
from ..db.models import GithubEvent
from ..web import ApiError
from ..worker.broker import HANDLE_EVENTS, wake_worker
from ..worker.records import add_log
from .events import read_event

LARGEST_BODY = 25 * 2 ** 20  # bytes; GitHub sends no larger event
LONGEST_SAVING = 8  # seconds; GitHub waits 10
ONE_ENTRY_IN = timedelta(minutes=10)  # for each reason of a refusal, so that nobody can fill the log
log = logging.getLogger(__name__)
router = APIRouter()


@router.post(WEBHOOK, status_code=202, include_in_schema=False)
async def take_event(request: Request) -> Response:
    """Until the signature is checked it only reads the bytes. A saved event gets 202 also without the worker."""
    state = request.app.state
    signature = request.headers.get("x-hub-signature-256")
    if not signature:
        raise await _refused(request, 401, "The event has no signature", "it has no signature")
    body = await _body(request)
    expected = "sha256=" + hmac.new(state.settings.github_webhook_secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), signature.encode()):
        raise await _refused(request, 401, "The signature of the event is wrong", "the signature is wrong")
    name, delivery_id = request.headers.get("x-github-event"), request.headers.get("x-github-delivery")
    try:
        if not name or not delivery_id:
            raise ValueError("A header is missing")
        payload = json.loads(body, parse_constant=_no_json)
        if not isinstance(payload, dict):
            raise ValueError("The event is not an object")
        is_used = read_event(name, payload) is not None
    except (ValueError, RecursionError):
        raise await _not_valid(request) from None
    if not is_used:
        return Response(status_code=202)
    event = {"delivery_id": delivery_id, "name": name, "payload": payload, "received_at": state.clock()}
    try:
        await _in_database(request, lambda session: session.execute(
            insert(GithubEvent).values(event).on_conflict_do_nothing()))
    except sa.exc.DataError:  # a value that PostgreSQL does not take: it would fail again each time
        raise await _not_valid(request) from None
    except (sa.exc.SQLAlchemyError, TimeoutError) as error:
        log.error("The event %s was not saved: %s", delivery_id, type(error).__name__)
        raise ApiError(503, "The event was not saved") from None
    return Response(status_code=202, background=BackgroundTask(wake_worker, state.settings, HANDLE_EVENTS))


def _no_json(constant: str):
    raise ValueError(f"{constant} is not JSON")


async def _body(request: Request) -> bytes:
    """The raw body. It keeps never more than `LARGEST_BODY`."""
    body = bytearray()
    async for part in request.stream():
        if len(body) + len(part) > LARGEST_BODY:
            raise await _refused(request, 413, "The event is too large", "it is too large")
        body += part
    return bytes(body)


async def _not_valid(request: Request) -> ApiError:
    return await _refused(request, 400, "The event is not valid", "it is not a valid event")


async def _refused(request: Request, status: int, text: str, reason: str) -> ApiError:
    """The error to raise. The log gets one entry for a reason in ten minutes, also when the database is off."""
    state = request.app.state
    now, last = state.clock(), getattr(state, "refusals", {})
    if reason not in last or now - last[reason] >= ONE_ENTRY_IN:
        state.refusals = last | {reason: now}
        entry = f"An event of GitHub was refused: {reason}"
        try:
            await _in_database(request, lambda session: add_log(session, now, entry, problem=True))
        except (sa.exc.SQLAlchemyError, TimeoutError):
            log.warning("%s", entry)
    return ApiError(status, text)


async def _in_database(request: Request, change: Callable[[Session], Any]) -> None:
    """One transaction in a thread. A database that hangs costs `LONGEST_SAVING`, and then TimeoutError comes."""
    def work():
        with Session(request.app.state.engine) as session:
            change(session)
            session.commit()

    with anyio.fail_after(LONGEST_SAVING):
        await anyio.to_thread.run_sync(work, abandon_on_cancel=True)
