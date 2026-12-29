"""The messages between the processes, in Redis. They only say "look now": the database holds all work, so a lost
message, a doubled one or an empty Redis does no harm."""
import asyncio
import logging
from collections.abc import AsyncGenerator
from uuid import uuid4

import redis
from redis.asyncio import Redis
from redis.exceptions import RedisError
from taskiq.message import TaskiqMessage
from taskiq_redis import ListQueueBroker

from ..settings import Settings

QUEUE = "platform"
WAKE = "wake"  # the task that does what waits
HANDLE_EVENTS = "handle_events"  # the task for the saved events of GitHub
SWEEP = "sweep"  # the task that compares the database with GitHub
log = logging.getLogger(__name__)


class Broker(ListQueueBroker):
    """A message leaves Redis when the worker takes it. So nothing gives a long review to a second task, as a broker
    with a later acknowledgement does. The broker of the package ends at each problem of Redis; this one waits."""

    def __init__(self, url: str):
        super().__init__(url, queue_name=QUEUE, socket_connect_timeout=5)

    async def listen(self) -> AsyncGenerator[bytes, None]:
        works = True
        while True:
            try:
                async with Redis(connection_pool=self.connection_pool) as connection:
                    message = await connection.brpop(self.queue_name, timeout=2)
                works = True
            except (RedisError, OSError) as error:
                if works:
                    log.warning("Redis does not answer: %s", error)
                works = False
                await asyncio.sleep(1)
                continue
            if message:
                yield message[1]


def wake_worker(settings: Settings, task: str = WAKE) -> None:
    """Call it after the commit of each change of the queue: the worker then sets the open statuses and starts the next
    reviews at once. It works in a plain `def`, and it never fails: without Redis the worker finds the change with its
    next look, 5 seconds later. `task` is the name of another task without arguments."""
    message = TaskiqMessage(task_id=uuid4().hex, task_name=task, labels={}, args=[], kwargs={})
    try:
        with redis.Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2) as connection:
            connection.lpush(QUEUE, message.model_dump_json())
    except (RedisError, OSError) as error:
        log.warning("The worker was not woken: %s", error)
