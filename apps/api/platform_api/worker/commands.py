"""The worker and the scheduler as processes."""
import asyncio
import logging
import signal
import sys
from collections.abc import Callable, Coroutine
from contextlib import suppress
from typing import Any

import sqlalchemy as sa
from taskiq import TaskiqScheduler
from taskiq.api import run_scheduler_task
from taskiq.schedule_sources import LabelScheduleSource

from ..clock import Clock, utc_now
from ..db.migrate import wait_for_current_version
from ..settings import Settings
from .tasks import new_broker
from .worker import Pace, Worker

log = logging.getLogger(__name__)


def new_worker(settings: Settings, engine: sa.Engine, clock: Clock = utc_now, pace: Pace = Pace()) -> Worker:
    """The worker with all its tasks. Call it inside of the event loop in which it runs."""
    broker = new_broker(settings)
    worker = Worker(settings, engine, broker, clock, pace)
    broker.add_dependency_context({Worker: worker})
    return worker


def run_worker(settings: Settings, engine: sa.Engine) -> None:
    async def work():
        await new_worker(settings, engine).run()

    _run("worker", engine, work)


def new_scheduler(settings: Settings) -> TaskiqScheduler:
    """The scheduler of all tasks that have a schedule in `TASKS`."""
    broker = new_broker(settings)
    return TaskiqScheduler(broker, [LabelScheduleSource(broker)])


def run_scheduler(settings: Settings, engine: sa.Engine) -> None:
    async def work():
        await run_scheduler_task(new_scheduler(settings))

    _run("scheduler", engine, work)


def _run(name: str, engine: sa.Engine, work: Callable[[], Coroutine[Any, Any, None]]) -> None:
    """Runs until TERM. The first process of a container gets no default action for this signal."""
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    log.setLevel(logging.INFO)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit())  # while it waits for the database
    wait_for_current_version(engine)

    async def until_term():
        task = asyncio.ensure_future(work())
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, task.cancel)
        log.info("The %s is running", name)
        with suppress(asyncio.CancelledError):
            await task

    asyncio.run(until_term())
