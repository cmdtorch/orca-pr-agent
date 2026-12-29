"""The list of repositories: installations of the App, and the repositories that the server file turns off."""
from collections.abc import Sequence
from datetime import datetime
from fnmatch import fnmatchcase

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..db.models import PullRequest, Repository, Review, ReviewState
from ..queue import changes
from ..worker import records
from ..worker.bridge import Bridge
from ..worker.records import Subject


async def read_skip_repos(bridge: Bridge) -> list[str]:
    """`skip_repos` of the server file, for `is_skipped`. It asks only the reviewer, not GitHub. Raises BridgeError."""
    found = await bridge.call("settings", timeout=20)
    return found["settings"]["skip_repos"]["value"] or []


def is_skipped(repository: str, skip_repos: Sequence[str]) -> bool:
    """Whether the server file turns a repository off: the same rule as `matches` in prbot.py."""
    return any(fnmatchcase(repository, pattern) or fnmatchcase(repository.rsplit("/", 1)[-1], pattern)
               for pattern in skip_repos)


def installed(session: Session) -> dict[str, tuple[int, bool]]:
    """The repositories with the App by name: (id, whether the team leads have it on)."""
    return {name: (id, is_on) for id, name, is_on in session.execute(
        sa.select(Repository.id, Repository.name, Repository.is_on).where(Repository.removed_at.is_(None))
        .order_by(Repository.name))}


def install(session: Session, name: str, at: datetime, now: datetime) -> None:
    """The App was installed at the time `at`: a new repository is on; one that comes back keeps the switch of the team
    leads. A repository that has the App already does not change, and neither does one that was removed after `at`."""
    id = session.scalar(insert(Repository).values(name=name, is_on=True, installed_at=at)
                        .on_conflict_do_nothing().returning(Repository.id))
    if id is None:
        repository = _lock(session, name)
        if not repository.removed_at or repository.removed_at > at:
            return
        id, repository.installed_at, repository.removed_at = repository.id, at, None
        session.flush()
    records.add_log(session, now, f"The App was installed on {name}", about=Subject(id))


def remove(session: Session, name: str, at: datetime, now: datetime) -> None:
    """The App was removed at the time `at`. Nothing changes when it was installed after that."""
    repository = _lock(session, name)
    if not repository or repository.removed_at or repository.installed_at > at:
        return
    ended = changes.remove_repository(session, repository.id, now)
    repository.removed_at = at
    records.add_log(session, now, f"The App was removed from {name}", about=Subject(repository.id))
    _log_ended(session, ended, now)


def end_waiting(session: Session, repository_id: int, now: datetime) -> None:
    """The server file turned the repository off: its waiting reviews end. `is_on` stays, it is the switch of the team
    leads."""
    waiting = session.scalars(sa.select(PullRequest.id).join(Review, Review.pull_request_id == PullRequest.id).where(
        PullRequest.repository_id == repository_id, Review.state == ReviewState.WAITING).order_by(PullRequest.id)).all()
    ended = [changes.cancel_waiting(session, id, now, reason=changes.REPOSITORY_OFF) for id in waiting]
    _log_ended(session, [review for review in ended if review], now)


def _log_ended(session: Session, reviews: Sequence[Review], now: datetime) -> None:
    for review in reviews:
        log_cancelled(session, review, now)


def log_cancelled(session: Session, review: Review, now: datetime) -> None:
    pull_request = review.pull_request
    records.add_log(session, now, f"The review was cancelled: {review.cancel_reason}",
                    about=Subject(pull_request.repository_id, pull_request.number))


def _lock(session: Session, name: str) -> Repository | None:
    return session.scalar(sa.select(Repository).where(Repository.name == name).with_for_update(key_share=True)
                          .execution_options(populate_existing=True))
