"""The worker: gives signs of life, takes messages, looks every 5 seconds for work, and recovers what a stop of the
server interrupted."""
import asyncio
import logging
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session
from taskiq.acks import AcknowledgeType
from taskiq.api import run_receiver_task

from ..clock import Clock
from ..queue import changes
from ..queue.dispatch import dispatch
from ..settings import Settings
from ..triggers.events import Events
from ..triggers.sweep import Sweep
from . import records
from .bridge import Bridge, BridgeError
from .broker import Broker
from .records import OpenStatus, Subject
from .run import Run

STOPPED = "The server stopped during the review"
RUN_REVIEW = "run_review"  # the name of the task
MOST_PARALLEL = 10
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Pace:
    """Real seconds. A test makes them short."""
    tick: float = 5  # between two looks for work
    beat: float = 15  # between two signs of life
    watch: float = 1  # between two looks for a cancel of a running review
    kill_after: float = 5  # from TERM to KILL
    longest_run: float = 2 * 60 * 60  # the model has 40 minutes; a hanging `git` would else hold its place for ever
    database_pause: float = 2  # before a change of the database is tried again


@dataclass(frozen=True)
class Unsettled:
    """An attempt that gave no result. It ends as soon as it is known whether GitHub has its review."""
    error: str
    pause: timedelta | None  # before the next attempt
    error_status: bool  # the commit has the status `error` already
    since: datetime


class Worker:
    """There is only one. Everything here runs in one event loop; the database is asked in threads."""

    GIVE_UP_AFTER = timedelta(minutes=10)  # without an answer of GitHub about the last attempt

    def __init__(self, settings: Settings, engine: sa.Engine, broker: Broker, clock: Clock, pace: Pace = Pace()):
        self.settings, self.engine, self.broker, self.clock, self.pace = settings, engine, broker, clock, pace
        self.bridge = Bridge(settings, kill_after=pace.kill_after)
        self.events, self.sweep = Events(self), Sweep(self)
        self._active: set[int] = set()  # the reviews that a task works on
        self._unsettled: dict[int, Unsettled] = {}
        self._settling: set[int] = set()
        self._status_pauses: dict[int, tuple[datetime, timedelta]] = {}  # by review: the next try, the pause before it
        self._problems: dict[str, str] = {}  # what does not work now: the text that is in the log already
        self._max_parallel = 1  # until the settings were read
        self._one_tick = asyncio.Lock()
        self._background: set[asyncio.Task] = set()
        self._stopping = False

    async def run(self) -> None:
        """Works until it is cancelled. Then the reviewers are stopped, and their reviews stay `running`: the next start
        finds them."""
        try:
            for review_id in await self._until_it_works(lambda: self.db(records.interrupted)):
                self._keep_unsettled(review_id)
            async with asyncio.TaskGroup() as group:
                group.create_task(self._every(self.pace.beat, self._beat))
                group.create_task(self._every(self.pace.tick, self.tick))
                group.create_task(self._every(self.pace.tick, self.events.handle))
                group.create_task(self._until_it_works(self.sweep.run))  # what came while the server was off
                group.create_task(run_receiver_task(self.broker, ack_time=AcknowledgeType.WHEN_RECEIVED))
        finally:
            await self._end_background()
            await self.broker.shutdown()

    # Tools, also for the tasks of other parts

    async def db(self, change: Callable[..., Any], *args: Any, **options: Any) -> Any:
        """`change(session, *args, **options)` in one transaction, which is committed. It gives plain data: the session
        is closed. When the database does not answer it is tried three times."""
        def work():
            with Session(self.engine) as session:
                result = change(session, *args, **options)
                session.commit()
                return result

        for tries_left in (2, 1, 0):
            try:
                return await asyncio.to_thread(work)
            except sa.exc.OperationalError:
                if not tries_left:
                    raise
                await asyncio.sleep(self.pace.database_pause)

    async def send(self, task: str, *args: Any) -> None:
        """Sends a message to the worker. Without Redis it is lost, and the log says so."""
        try:
            await self.broker.find_task(task).kiq(*args)
        except Exception as error:
            await self.problem("redis", f"A message to the worker was not sent: {error.__cause__ or error}")
        else:
            self.works("redis")

    def clean(self, text: str) -> str:
        """A text of an error or a log entry, ready to be saved."""
        return records.clean(self.settings, text)

    async def problem(self, key: str, text: str, about: OpenStatus | Subject | None = None) -> None:
        """A log entry about something that fails again and again: only the first time, until `works(key)`."""
        text = self.clean(text)
        if key not in self._problems:
            self._problems[key] = text
            await self.db(records.add_log, self.clock(), text, True, about)

    def works(self, key: str) -> None:
        self._problems.pop(key, None)

    def start(self, work: Coroutine[Any, Any, None]) -> None:
        """Runs `work` beside everything else, until the worker stops."""
        if self._stopping:
            return work.close()

        async def guarded():
            try:
                await work
            except Exception:
                log.exception("A part of the worker failed")

        task = asyncio.create_task(guarded())
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def _end_background(self) -> None:
        """It must not be left to `asyncio.run`: that cancels all tasks at once, also the one of asyncio that connects
        the pipes of a new process. The start of this process then never ends, and the worker hangs."""
        self._stopping = True
        for task in self._background:
            task.cancel()
        await asyncio.gather(*self._background, return_exceptions=True)

    # The loops

    async def _every(self, seconds: float, action: Callable[[], Awaitable[None]]) -> None:
        while True:
            await self._until_it_works(action)
            await asyncio.sleep(seconds)

    async def _until_it_works(self, action: Callable[[], Awaitable[Any]]) -> Any:
        """The database can be off for a while. The process goes on, and the output says it once."""
        failed = False
        while True:
            try:
                result = await action()
                if failed:
                    log.warning("The worker works again")
                return result
            except Exception as error:
                if not failed:
                    log.exception("The worker cannot work: %s", self.clean(str(error)))
                failed = True
                await asyncio.sleep(self.pace.database_pause)

    async def _beat(self) -> None:
        await self.db(records.beat, self.clock(), list(self._active))

    async def tick(self) -> None:
        """Does what waits. The statuses come before the start of reviews: the status `error` of a cancelled review must
        not replace the `pending` of a new review of the same commit."""
        async with self._one_tick:
            for review_id in await self.db(records.without_sign_of_life, self.clock()):
                if review_id not in self._active and review_id not in self._unsettled:
                    self._keep_unsettled(review_id)
            for review_id in self._unsettled.keys() - self._settling:
                self.start(self._settle(review_id))
            await self._set_open_statuses()
            await self._start_reviews()

    # The start of reviews

    async def _start_reviews(self) -> None:
        if not await self.db(records.something_can_start, self.clock()):
            return  # the settings are read only when their value counts
        max_parallel = await self._read_max_parallel()
        for review_id in await self.db(dispatch, self.clock(), max_parallel):
            await self.send(RUN_REVIEW, review_id)

    async def _read_max_parallel(self) -> int:
        """The limit of now. While the settings cannot be read the last one counts."""
        try:
            found = await self.bridge.call("settings", team=await self.db(records.team_settings), timeout=20)
            value = found["settings"]["max_parallel"]["value"]
            if type(value) is not int:
                raise BridgeError("failed", f"`max_parallel` is not a number: {value}")
        except BridgeError as error:
            await self.problem("settings", f"The settings of the server were not read: {error}")
        else:
            self.works("settings")
            self._max_parallel = min(MOST_PARALLEL, max(1, value))
        return self._max_parallel

    async def run_review(self, review_id: int) -> None:
        """The task of a review that `dispatch` started. A second message for it does nothing."""
        if review_id in self._active:
            return
        self._active.add(review_id)
        try:
            if attempted := await self.db(records.start_attempt, review_id, self.clock()):
                await Run(self, attempted).run()
        finally:
            self._active.discard(review_id)
        await self.tick()  # the next review starts at once

    # Attempts without a result

    def _keep_unsettled(self, review_id: int, error: str = STOPPED, pause: timedelta | None = None,
                        error_status: bool = False) -> None:
        self._unsettled[review_id] = Unsettled(error, pause, error_status, self.clock())

    async def settle(self, review_id: int, error: str, pause: timedelta | None, error_status: bool) -> None:
        """Ends an attempt that failed with `error`. While GitHub does not answer the loop tries it again."""
        self._keep_unsettled(review_id, error, pause, error_status)
        await self._settle(review_id)

    async def _settle(self, review_id: int) -> None:
        if review_id in self._settling:
            return
        self._settling.add(review_id)
        try:
            settled = await self._is_settled(review_id, self._unsettled[review_id])
            if settled:
                del self._unsettled[review_id]
        finally:
            self._settling.discard(review_id)
        if settled and review_id not in self._active:
            self.start(self.tick())

    async def _is_settled(self, review_id: int, unsettled: Unsettled) -> bool:
        attempted = await self.db(records.running_attempt, review_id)
        if not attempted:
            return True
        if attempted.cancelled:
            await self.db(records.save_cancelled, attempted, self.clock())
            return True
        give_up = attempted.app_removed or self.clock() - unsettled.since > self.GIVE_UP_AFTER
        if (attempted.is_last or attempted.publishing) and not give_up:
            try:  # it waits up to 30 seconds for a reviewer that still works
                found = await self.bridge.call("recover", attempted.number, repository=attempted.repository)
            except BridgeError as error:
                log.warning("Review %s: %s", review_id, self.clean(str(error)))
                if attempted.is_last:
                    return False
                found = {"outcome": "none"}  # the next attempt finds it
            if found["outcome"] == "published" and await self.db(records.is_new_review, review_id, found):
                await self.db(records.save_published, review_id, found, self.clock())
                return True
        if not unsettled.error_status and not give_up and await self.db(records.would_fail, review_id, self.clock()):
            try:
                await self.bridge.call("status", attempted.number, "error", "The review failed", "--head",
                                       attempted.head, "--always", repository=attempted.repository)
            except BridgeError as error:
                log.warning("Review %s: %s", review_id, self.clean(str(error)))
                return False
        await self.db(records.save_failed, attempted, self.clock(), unsettled.error, unsettled.pause)
        return True

    # The status of cancelled reviews

    async def _set_open_statuses(self) -> None:
        found = await self.db(records.open_statuses)
        self._status_pauses = {status.review_id: self._status_pauses[status.review_id] for status in found
                               if status.review_id in self._status_pauses}
        await asyncio.gather(*(self._set_open_status(status) for status in found))

    async def _set_open_status(self, status: OpenStatus) -> None:
        now, key = self.clock(), f"status {status.review_id}"
        next_try, pause = self._status_pauses.get(status.review_id, (now, timedelta(seconds=30)))
        if now < next_try:
            return
        try:
            await self.bridge.call("status", status.number, "error", "The review was cancelled", "--head", status.head,
                                   repository=status.repository, timeout=20)
        except BridgeError as error:
            self._status_pauses[status.review_id] = now + pause, min(pause * 2, timedelta(hours=1))
            text = f"The status of the cancelled review of #{status.number} was not set: {error}"
            await self.problem(key, text, status)
        else:
            await self.db(records.set_status_pending, status.review_id, False)
            self.works(key)
