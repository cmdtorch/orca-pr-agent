"""The timer: compares the database with GitHub, and so finds what the events missed."""
import asyncio
import logging
from typing import TYPE_CHECKING

import sqlalchemy as sa

from ..worker.bridge import BridgeError
from ..worker.records import Subject, team_settings
from . import repositories
from .pull_requests import Report, open_ones, refresh, save_open

if TYPE_CHECKING:
    from ..worker.worker import Worker

AT_ONCE = 4  # repositories
LONGEST_LIST = 300  # seconds for the repositories of all installations
log = logging.getLogger(__name__)


class Sweep:
    def __init__(self, worker: "Worker"):
        self.worker = worker
        self.running = False
        self._places = asyncio.Semaphore(AT_ONCE)

    async def run(self) -> None:
        """One pass over all repositories. While one runs a second one does nothing. It fails only when the database
        does not answer."""
        if self.running:
            return
        self.running = True
        try:
            await self._update_repositories()
            await self._look_for_pull_requests()
        finally:
            self.running = False

    async def _update_repositories(self) -> None:
        """An answer that failed changes nothing: the known repositories stay."""
        worker = self.worker
        asked_at = worker.clock()  # what an event brings after this time is newer than the answer
        try:
            found = await worker.bridge.call("repos", timeout=LONGEST_LIST)
        except BridgeError as error:
            await worker.problem("repositories", f"The repositories of the App were not read: {error}")
            return
        worker.works("repositories")
        names = {repository["name"] for repository in found["repositories"]}
        await worker.events.handle_installations()  # they know the exact time
        known = (await worker.db(repositories.installed)).keys()
        for name in sorted(names - known):
            await worker.db(repositories.install, name, asked_at, worker.clock())
        for name in sorted(known - names):
            await worker.db(repositories.remove, name, asked_at, worker.clock())

    async def _look_for_pull_requests(self) -> None:
        worker = self.worker
        try:
            skip_repos = await repositories.read_skip_repos(worker.bridge)
        except BridgeError as error:
            await worker.problem("skip_repos", f"The settings of the server were not read: {error}")
            return
        worker.works("skip_repos")
        looks = []
        for name, (id, is_on) in (await worker.db(repositories.installed)).items():
            if repositories.is_skipped(name, skip_repos):
                await worker.db(repositories.end_waiting, id, worker.clock())
            elif is_on:
                looks.append(self._look(id, name))
        failed = [error for error in await asyncio.gather(*looks, return_exceptions=True) if error]
        await worker.tick()
        if failed:
            raise failed[0]

    async def _look(self, repository_id: int, name: str) -> None:
        """One repository. A failure does not stop the others."""
        key, worker = f"sweep {name}", self.worker
        async with self._places:
            try:
                await self._compare(repository_id, name)
            except BridgeError as error:
                await worker.problem(key, f"The pull requests of {name} were not read: {error}", Subject(repository_id))
            except sa.exc.OperationalError:
                raise
            except Exception:
                log.exception("The pull requests of %s were not compared", name)
            else:
                worker.works(key)

    async def _compare(self, repository_id: int, name: str) -> None:
        worker = self.worker
        team = await worker.db(team_settings, repository_id)
        before = await worker.db(open_ones, repository_id)
        found = await worker.bridge.call("select", repository=name, team=team)
        ask = await worker.db(save_open, repository_id, found, before, worker.clock())
        failed = None
        for number in ask:
            try:
                await refresh(worker.db, worker.bridge, worker.clock, repository_id, number, Report(worker.clock()))
            except BridgeError as error:
                failed = error if error.code != "not_found" else failed
        if failed:
            raise failed
