"""One attempt of one review: starts the reviewer, saves what it says, answers its question, stops it after a cancel,
and saves the end."""
import asyncio
import logging
from typing import TYPE_CHECKING

from ..queue import changes, limits
from . import records
from .bridge import Message, Process
from .records import Attempted

if TYPE_CHECKING:
    from .worker import Worker

log = logging.getLogger(__name__)


class Run:
    def __init__(self, worker: "Worker", attempted: Attempted):
        self.worker, self.attempted = worker, attempted
        self.newer_commit = self.too_long = False
        self.error_status = False  # the reviewer itself has set the status `error`

    async def run(self) -> None:
        attempted, worker = self.attempted, self.worker
        options = ["--attempt", attempted.count] + (["--asked"] if attempted.asked else [])
        async with worker.bridge.start("run", attempted.number, *options, repository=attempted.repository,
                                       team=attempted.team) as process:
            watch = asyncio.create_task(self._watch(process))
            try:
                async for message in process.messages():
                    await self._take(message, process)
            finally:
                watch.cancel()
        await self._end(message)

    async def _watch(self, process: Process) -> None:
        """Stops the reviewer after a cancel, or when it works for too long."""
        end = asyncio.get_running_loop().time() + self.worker.pace.longest_run
        while True:
            await asyncio.sleep(self.worker.pace.watch)
            try:
                if await self.worker.db(records.cancel_is_requested, self.attempted.review_id):
                    return process.stop()
            except Exception:
                log.exception("It is not known whether review %s was cancelled", self.attempted.review_id)
            if asyncio.get_running_loop().time() > end:
                self.too_long = True
                return process.stop()

    async def _take(self, message: Message, process: Process) -> None:
        """Saves a message of progress. A final message comes to `_end`."""
        attempted, worker = self.attempted, self.worker
        now, db = worker.clock(), worker.db
        match message["event"]:
            case "log":
                await db(records.add_log, now, worker.clean(message["text"]), message["problem"], attempted)
            case "step":
                await db(records.save_step, attempted.attempt_id, message["name"], now)
            case "limits":
                await db(limits.save_report, now, message)
            case "tokens":
                await db(records.save_tokens, attempted.attempt_id, message["tokens"])
            case "pull_request":
                if await db(records.save_pull_request, attempted, message["pull_request"], now):
                    self._stop_for_newer_commit(process)
            case "status" if message["head"] == attempted.head:
                await db(records.set_status_pending, attempted.review_id, message["state"] == "pending")
                self.error_status = message["state"] == "error"
            case "status" if message["state"] == "pending":  # a commit that came after `pull_request`
                await db(records.save_head, attempted, message["head"], now)
                self._stop_for_newer_commit(process)
            case "publishing":
                go = not self.newer_commit and await db(changes.mark_publishing, attempted.review_id, now)
                await process.answer("go" if go else "stop")

    def _stop_for_newer_commit(self, process: Process) -> None:
        """The new commit gets a review of its own, with a full count of attempts."""
        self.newer_commit = True
        process.stop()

    async def _end(self, final: Message) -> None:
        attempted, worker = self.attempted, self.worker
        now = worker.clock()
        if final.get("outcome") == "published":
            await worker.db(records.save_published, attempted.review_id, final, now)
        elif final.get("code") == "limit":  # also after a cancel or a newer commit: the queue must know it
            await worker.db(records.save_refused, attempted, now, final["limit"], final["resets_at"])
        elif self.newer_commit:
            await worker.db(records.save_cancelled, attempted, now, changes.NEWER_COMMIT)
        elif final["event"] == "result":
            await worker.db(records.save_unpublished, attempted, final, now)
        else:
            if self.too_long:
                error = f"The reviewer gave no answer in {round(worker.pace.longest_run / 60)} minutes"
            else:
                error = final.get("text") or "The reviewer was stopped"
            await worker.settle(attempted.review_id, worker.clean(error), changes.RETRY_PAUSE, self.error_status)
