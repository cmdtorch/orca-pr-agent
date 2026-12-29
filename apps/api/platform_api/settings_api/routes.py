"""The routes of the repositories and of the settings.

A change of settings is `PATCH {"set": {name: value}, "remove": [name]}`; both parts are optional. A removed setting
comes from the next weaker place again. `null` is no value: it is refused, so nobody removes a value by accident. One
wrong name or value refuses the whole request.
"""
import asyncio
import json
import logging
from typing import Any, Literal

import sqlalchemy as sa
from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict
from sqlalchemy.dialects.postgresql import insert

from ..clock import Clock
from ..db.models import CommonSetting, LogEntry, Repository, RepositorySetting
from ..masking import mask_secrets
from ..queue import changes
from ..settings import Settings
from ..triggers import repositories
from ..web import ApiError, ClockOfServer, DbSession, SettingsOfServer, SignedIn, no_answer
from ..worker.bridge import Bridge, BridgeError
from ..worker.broker import SWEEP, wake_worker
from ..worker.records import clean, plain, team_settings
from .values import APPROVAL, COMMON, OF_REPOSITORY, Check

router = APIRouter(prefix="/api/v1")
log = logging.getLogger(__name__)

NOT_READ = "The settings of the server were not read"


class RepositoryAnswer(BaseModel):
    name: str
    is_on: bool
    turned_off_by: Literal["team_lead", "server_file"] | None  # the server file, when both did
    own_rules: int  # how many settings the team leads have set for this repository alone


class Setting(BaseModel):
    value: Any  # in use now
    source: Literal["config", "server", "team_common", "repository_file", "team_repository", "server_repository"] | None
    team_value: Any  # what the team leads set here; null: nothing. Another place can be stronger
    read_only: bool


class SettingsAnswer(BaseModel):
    settings: dict[str, Setting]


class SettingsChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    set: dict[str, Any] = {}
    remove: list[str] = []


class TeamValues(BaseModel):
    team_values: dict[str, Any]  # all values that the team leads have set here


# Repositories


@router.get("/repositories")
def list_repositories(session: DbSession, settings: SettingsOfServer) -> list[RepositoryAnswer]:
    """All repositories of the App, by name."""
    installed, own_rules = repositories.installed(session), _own_rules(session)
    session.rollback()  # no transaction stays open while the reviewer works
    skip_repos = _skip_repos(settings)
    answers = []
    for name, (id, is_on) in installed.items():
        by = "server_file" if repositories.is_skipped(name, skip_repos) else None if is_on else "team_lead"
        answers.append(RepositoryAnswer(name=name, is_on=by is None, turned_off_by=by,
                                        own_rules=own_rules.get(id, 0)))
    return answers


@router.post("/repositories/{owner}/{name}/turn-off")
def turn_off(owner: str, name: str, session: DbSession, clock: ClockOfServer, settings: SettingsOfServer,
             me: SignedIn) -> RepositoryAnswer:
    """It works also when the reviewer does not answer, so it does not say whether the server file does the same."""
    repository = _lock(session, _find(session, f"{owner}/{name}"))
    if repository.is_on:
        for review in changes.turn_off_repository(session, repository.id, clock()):
            repositories.log_cancelled(session, review, clock())
        _add_log(session, clock, settings, me, "The repository was turned off", repository.id)
    answer = RepositoryAnswer(name=repository.name, is_on=False, turned_off_by="team_lead",
                              own_rules=_own_rules(session).get(repository.id, 0))
    session.commit()
    wake_worker(settings)  # the status of a review that waited between two attempts
    return answer


@router.post("/repositories/{owner}/{name}/turn-on")
def turn_on(owner: str, name: str, session: DbSession, clock: ClockOfServer, settings: SettingsOfServer,
            me: SignedIn) -> RepositoryAnswer:
    id = _find(session, f"{owner}/{name}")
    session.rollback()  # no transaction stays open while the reviewer works
    if repositories.is_skipped(f"{owner}/{name}", _skip_repos(settings)):
        raise ApiError(409, "The server file turns this repository off")
    repository = _lock(session, id)
    if not repository.is_on:
        repository.is_on = True
        _add_log(session, clock, settings, me, "The repository was turned on", id)
    answer = RepositoryAnswer(name=repository.name, is_on=True, turned_off_by=None,
                              own_rules=_own_rules(session).get(repository.id, 0))
    session.commit()
    wake_worker(settings, SWEEP)  # it finds what was opened while the repository was off
    return answer


def _own_rules(session: DbSession) -> dict[int, int]:
    """{id of a repository: number of its own settings}, without the repositories that have none."""
    owner = RepositorySetting.repository_id
    return {id: count for id, count in session.execute(sa.select(owner, sa.func.count()).group_by(owner))}


# Settings


@router.get("/settings")
def read_common_settings(session: DbSession, settings: SettingsOfServer) -> SettingsAnswer:
    team = team_settings(session)
    session.rollback()
    return _settings_answer(COMMON, team["common"], _in_use(settings, team))


@router.patch("/settings")
def change_common_settings(body: SettingsChange, session: DbSession, clock: ClockOfServer, settings: SettingsOfServer,
                           me: SignedIn) -> TeamValues:
    _check(body, COMMON)
    session.execute(sa.text("LOCK TABLE common_settings IN SHARE ROW EXCLUSIVE MODE"))  # one change after the other
    return _save(body, session, clock, settings, me)


@router.get("/repositories/{owner}/{name}/settings")
def read_repository_settings(owner: str, name: str, session: DbSession, settings: SettingsOfServer) -> SettingsAnswer:
    team = team_settings(session, _find(session, f"{owner}/{name}"))
    session.rollback()
    return _settings_answer(OF_REPOSITORY, team["repository"], _in_use(settings, team, f"{owner}/{name}"))


@router.patch("/repositories/{owner}/{name}/settings")
def change_repository_settings(owner: str, name: str, body: SettingsChange, session: DbSession, clock: ClockOfServer,
                               settings: SettingsOfServer, me: SignedIn) -> TeamValues:
    _check(body, OF_REPOSITORY)
    repository = _lock(session, _find(session, f"{owner}/{name}"))
    return _save(body, session, clock, settings, me, repository.id)


def _find(session: DbSession, name: str) -> int:
    id, _ = repositories.installed(session).get(name, (None, False))
    if id is None:
        raise ApiError(404, "The repository does not exist")
    return id


def _lock(session: DbSession, id: int) -> Repository:
    """Two changes of one repository come one after the other."""
    repository = session.scalar(sa.select(Repository).where(Repository.id == id, Repository.removed_at.is_(None))
                                .with_for_update(key_share=True).execution_options(populate_existing=True))
    if not repository:
        raise ApiError(404, "The repository does not exist")
    return repository


def _check(body: SettingsChange, checks: dict[str, Check]) -> None:
    for name in [*body.set, *body.remove]:
        if name not in checks:
            name = plain(name)
            raise ApiError(422, f"`{name}` cannot be changed here", name)
    for name, value in body.set.items():
        if name in body.remove:
            raise ApiError(422, f"`{name}` is set and removed in one request", name)
        if problem := checks[name](value):
            raise ApiError(422, f"`{name}` {problem}", name)


def _save(body: SettingsChange, session: DbSession, clock: Clock, settings: Settings, me: SignedIn,
          repository_id: int | None = None) -> TeamValues:
    """Saves the change of the common values, or of the ones of a repository, together with its log entry. The caller
    has checked the change and holds the lock."""
    if repository_id is None:
        table, owner, text = CommonSetting, {}, "The common settings were changed"
    else:
        table, owner, text = RepositorySetting, {"repository_id": repository_id}, "The settings were changed"
    rows = session.scalars(sa.select(table).filter_by(**owner).order_by(table.key))
    values = {row.key: row.value for row in rows}
    new = {name: value for name, value in sorted(body.set.items()) if name not in values or values[name] != value}
    removed = sorted(values.keys() & set(body.remove))
    for name, value in new.items():
        session.execute(insert(table).values(key=name, value=value, **owner)
                        .on_conflict_do_update(constraint=table.__table__.primary_key, set_={"value": value}))
    session.execute(sa.delete(table).filter_by(**owner).where(table.key.in_(removed)))
    if new or removed:
        what = [f"{name} = {json.dumps(value, ensure_ascii=False)}" for name, value in new.items()]
        what += [f"{name} removed" for name in removed]
        _add_log(session, clock, settings, me, f"{text}: {', '.join(what)}", repository_id)
    session.commit()
    wake_worker(settings)  # a higher `max_parallel` starts reviews at once
    return TeamValues(team_values={name: value for name, value in (values | new).items() if name not in removed})


def _add_log(session: DbSession, clock: Clock, settings: Settings, me: SignedIn, text: str,
             repository_id: int | None) -> None:
    session.add(LogEntry(at=clock(), login=me.login, text=mask_secrets(text, *settings.secrets),
                         repository_id=repository_id))


# What the reviewer says


def _settings_answer(checks: dict[str, Check], team: dict[str, Any], in_use: dict[str, Any]) -> SettingsAnswer:
    return SettingsAnswer(settings={
        name: Setting(**in_use[name], team_value=team.get(name), read_only=name in APPROVAL)
        for name in [*checks, *APPROVAL]})


def _in_use(settings: Settings, team: dict[str, Any], repository: str | None = None) -> dict[str, Any]:
    """{setting: {"value", "source"}}, for one repository or for all."""
    def listen(message):
        if message.get("problem"):  # `.pr-review.json` was not read. A review too uses the values of the last reading
            log.warning("%s", clean(settings, message["text"]))

    try:
        return asyncio.run(Bridge(settings).call("settings", repository=repository, team=team, listen=listen,
                                                 timeout=60 if repository else 20))["settings"]
    except BridgeError as error:
        raise no_answer(settings, NOT_READ, error) from None


def _skip_repos(settings: Settings) -> list[str]:
    try:
        return asyncio.run(repositories.read_skip_repos(Bridge(settings)))
    except BridgeError as error:
        raise no_answer(settings, NOT_READ, error) from None
