"""`GET /health`: whether each part of the product works. Everybody can ask, so the answer holds nothing else."""
import asyncio
from typing import Literal

import anyio
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy.orm import Session

from .db.models import WorkerHeartbeat
from .worker.records import NO_SIGN_OF_LIFE

LONGEST_CHECK = 3  # seconds for each of the two servers. They are asked at the same time
router = APIRouter()

type State = Literal["ok", "failed"]


class Health(BaseModel):
    database: State
    queue: State
    worker: State


@router.get("/health", responses={503: {"model": Health, "description": "A part of the product does not work"}})
async def check_health(request: Request, response: Response) -> Health:
    """Any error of a part is the answer `failed` and never an error of this route."""
    (database, worker), queue = await asyncio.gather(_check_database(request), _check_queue(request))
    if not (database and queue and worker):
        response.status_code = 503
    return Health(database=_state(database), queue=_state(queue), worker=_state(worker))


def _state(works: bool) -> State:
    return "ok" if works else "failed"


async def _check_database(request: Request) -> tuple[bool, bool]:
    """Whether the database and the worker work. The signs of life of the worker are in the database: without it the
    worker counts as failed, because it cannot work then."""
    state = request.app.state

    def last_sign_of_life():
        with Session(state.engine) as session:
            row = session.get(WorkerHeartbeat, 1)
            return row and row.at

    try:
        with anyio.fail_after(LONGEST_CHECK):
            at = await anyio.to_thread.run_sync(last_sign_of_life, abandon_on_cancel=True)
    except Exception:
        return False, False
    return True, at is not None and state.clock() - at < NO_SIGN_OF_LIFE


async def _check_queue(request: Request) -> bool:
    try:
        with anyio.fail_after(LONGEST_CHECK):
            async with Redis.from_url(request.app.state.settings.redis_url) as connection:
                return await connection.ping()
    except Exception:
        return False
