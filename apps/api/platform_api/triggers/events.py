"""The events of GitHub: what they say, and how the worker handles the saved ones."""
import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

from ..db.models import GithubEvent
from ..worker.bridge import BridgeError
from ..worker.records import Subject
from . import repositories
from .pull_requests import Report, refresh

if TYPE_CHECKING:
    from ..worker.worker import Worker

PUTS_IN = {"opened", "reopened", "ready_for_review", "synchronize"}
SAVES = {"closed", "converted_to_draft", "edited"}  # they only change the data; a closed one also leaves the queue
INSTALLS, REMOVES = {"created", "unsuspend"}, {"deleted", "suspend"}  # GitHub gives a suspended App no access
PULL_REQUEST, INSTALLATION, INSTALLATION_REPOSITORIES = "pull_request", "installation", "installation_repositories"
USED = {PULL_REQUEST: PUTS_IN | SAVES, INSTALLATION: INSTALLS | REMOVES,
        INSTALLATION_REPOSITORIES: {"added", "removed"}}

AT_ONCE = 4  # events that ask GitHub at one time
FIRST_PAUSE, LONGEST_PAUSE = timedelta(seconds=30), timedelta(hours=1)
KEEP_HANDLED = timedelta(days=30)
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class PullRequestEvent:
    repository: str
    number: int
    head: str
    puts_in: bool
    new_commit: bool


@dataclass(frozen=True)
class InstallationEvent:
    installed: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()
    names_missing: bool = False  # GitHub sent no list


def read_event(name: str, payload: Any) -> PullRequestEvent | InstallationEvent | None:
    """What the bot needs of an event, or None for one that it does not use. Raises ValueError for one that is not
    valid."""
    try:
        if name not in USED or payload["action"] not in USED[name]:
            return None
        action = payload["action"]
        if name == PULL_REQUEST:
            return PullRequestEvent(
                _is(str, payload["repository"]["full_name"]), _is(int, payload["pull_request"]["number"]),
                _is(str, payload["pull_request"]["head"]["sha"]), action in PUTS_IN, action == "synchronize")
        if name == INSTALLATION_REPOSITORIES:
            return InstallationEvent(_names(payload["repositories_added"]), _names(payload["repositories_removed"]))
        if payload.get("repositories") is None:
            return InstallationEvent(names_missing=True)
        names = _names(payload["repositories"])
        return InstallationEvent(installed=names) if action in INSTALLS else InstallationEvent(removed=names)
    except (KeyError, TypeError) as error:
        raise ValueError(f"The event `{name}` is not valid") from error


def _is(kind: type, value: Any) -> Any:
    if type(value) is not kind:
        raise TypeError
    return value


def _names(found: Any) -> tuple[str, ...]:
    return tuple(_is(str, repository["full_name"]) for repository in _is(list, found))


class Events:
    """The part of the worker that handles the saved events. An event that cannot be handled now stays unhandled and is
    tried again after a pause; the other events do not wait for it."""

    def __init__(self, worker: "Worker"):
        self.worker = worker
        self._handling: set[str] = set()  # delivery ids
        self._pauses: dict[str, tuple[datetime, timedelta]] = {}  # the next try, the pause after it
        self._installations = asyncio.Lock()
        self._places = asyncio.Semaphore(AT_ONCE)

    async def handle(self) -> None:
        """Starts the handling of what is new or due. It does not wait for GitHub. Installations come first: an event of
        a new repository needs them."""
        await self.handle_installations()
        for delivery_id in await self.worker.db(_unhandled, [PULL_REQUEST]):
            if delivery_id not in self._handling and self._is_due(delivery_id):
                self._handling.add(delivery_id)
                self.worker.start(self._handle_pull_request(delivery_id))

    async def handle_installations(self) -> None:
        """In the order in which they came. They need only the database."""
        async with self._installations:
            for delivery_id in await self.worker.db(_unhandled, [INSTALLATION, INSTALLATION_REPOSITORIES]):
                if self._is_due(delivery_id):
                    await self._try(delivery_id)

    async def remove_old(self) -> None:
        await self.worker.db(_remove_old, self.worker.clock() - KEEP_HANDLED)

    def _is_due(self, delivery_id: str) -> bool:
        return delivery_id not in self._pauses or self._pauses[delivery_id][0] <= self.worker.clock()

    async def _handle_pull_request(self, delivery_id: str) -> None:
        try:
            async with self._places:
                await self._try(delivery_id)
        finally:
            self._handling.discard(delivery_id)

    async def _try(self, delivery_id: str) -> None:
        worker = self.worker
        try:
            if saved := await worker.db(_load, delivery_id):  # else another call has just handled it
                name, payload, received_at = saved
                event = read_event(name, payload)
                if isinstance(event, PullRequestEvent):
                    await self._apply_pull_request(event, received_at)
                elif event:
                    await self._apply_installation(event, received_at)
                await worker.db(_set_handled, delivery_id, worker.clock())
        except Exception as error:
            _, pause = self._pauses.get(delivery_id, (None, FIRST_PAUSE))
            self._pauses[delivery_id] = worker.clock() + pause, min(pause * 2, LONGEST_PAUSE)
            if not isinstance(error, BridgeError):  # that one is in the log of the product already
                log.exception("The event %s was not handled", delivery_id)
        else:
            self._pauses.pop(delivery_id, None)
            worker.start(worker.tick())

    async def _apply_pull_request(self, event: PullRequestEvent, received_at: datetime) -> None:
        worker = self.worker
        repository_id, is_on = (await worker.db(repositories.installed)).get(event.repository, (None, False))
        if not is_on:
            return  # when it is on again the timer finds what is open then
        report = Report(received_at, event.head if event.new_commit else None) if event.puts_in else None
        key = f"events {event.repository}"
        try:
            if repositories.is_skipped(event.repository, await repositories.read_skip_repos(worker.bridge)):
                return
            await refresh(worker.db, worker.bridge, worker.clock, repository_id, event.number, report)
        except BridgeError as error:
            if error.code == "not_found":
                return  # GitHub has deleted it
            text = f"The pull request #{event.number} of {event.repository} was not read: {error}"
            await worker.problem(key, text, Subject(repository_id, event.number))
            raise
        worker.works(key)

    async def _apply_installation(self, event: InstallationEvent, received_at: datetime) -> None:
        worker = self.worker
        if event.names_missing:
            worker.start(worker.sweep.run())  # it asks GitHub for the list
        for change, names in ((repositories.install, event.installed), (repositories.remove, event.removed)):
            for name in names:  # one transaction for each: it holds the locks of one repository only
                await worker.db(change, name, received_at, worker.clock())


def _unhandled(session: Session, names: list[str]) -> list[str]:
    return list(session.scalars(sa.select(GithubEvent.delivery_id).where(
        GithubEvent.handled_at.is_(None), GithubEvent.name.in_(names))
        .order_by(GithubEvent.received_at, GithubEvent.delivery_id)))


def _load(session: Session, delivery_id: str) -> tuple[str, Any, datetime] | None:
    event = session.get_one(GithubEvent, delivery_id)
    return None if event.handled_at else (event.name, event.payload, event.received_at)


def _set_handled(session: Session, delivery_id: str, now: datetime) -> None:
    session.get_one(GithubEvent, delivery_id).handled_at = now


def _remove_old(session: Session, before: datetime) -> None:
    session.execute(sa.delete(GithubEvent).where(GithubEvent.handled_at < before))
