"""The tasks of the worker. A new task is a function in `TASKS`, with a schedule in UTC when it has a fixed time.

In async code of the worker `await worker.send("name", argument)` sends a message. A task that fails is not repeated:
what it did not do must still be found in the database. A task gives its work to `worker.start`, which ends it when the
worker stops: taskiq leaves its running tasks alone then, and it swallows their cancel.
"""
from typing import Annotated

from taskiq import TaskiqDepends

from ..settings import Settings
from .broker import HANDLE_EVENTS, SWEEP, WAKE, Broker
from .worker import RUN_REVIEW, Worker

TheWorker = Annotated[Worker, TaskiqDepends()]


async def run_review(review_id: int, worker: TheWorker) -> None:
    worker.start(worker.run_review(review_id))


async def wake(worker: TheWorker) -> None:
    worker.start(worker.tick())


async def handle_events(worker: TheWorker) -> None:
    worker.start(worker.events.handle())


async def sweep(worker: TheWorker) -> None:
    worker.start(worker.sweep.run())


async def remove_old_events(worker: TheWorker) -> None:
    worker.start(worker.events.remove_old())


TASKS = {
    RUN_REVIEW: (run_review, {}),
    WAKE: (wake, {}),
    HANDLE_EVENTS: (handle_events, {}),
    SWEEP: (sweep, {"schedule": [{"cron": "*/15 * * * *"}]}),
    "remove_old_events": (remove_old_events, {"schedule": [{"cron": "0 3 * * *"}]}),
}


def new_broker(settings: Settings) -> Broker:
    """The broker with all tasks, for the worker and the scheduler."""
    broker = Broker(settings.redis_url)
    for name, (function, labels) in TASKS.items():
        broker.register_task(function, name, **labels)
    return broker
