"""What the routes of all sections use: what a route can take, and the form of errors.

    @router.post("/things/{number}")
    def change_thing(number: int, session: DbSession, clock: ClockOfServer, me: SignedIn) -> ThingAnswer:
        ...
        raise ApiError(409, "The thing is finished")
        ...
        session.add(LogEntry(at=clock(), login=me.login, text="..."))
        session.commit()  # nothing else saves the changes
"""
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from .clock import Clock
from .settings import Settings
from .worker.bridge import BridgeError
from .worker.records import clean


@dataclass(frozen=True)
class CurrentSession:
    """Who sends the request. `access.control` puts it into the request."""
    account_id: int
    login: str
    token_hash: str


def _session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as session:
        yield session


def _clock(request: Request) -> Clock:
    return request.app.state.clock


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _signed_in(request: Request) -> CurrentSession:
    return request.state.signed_in


DbSession = Annotated[Session, Depends(_session)]
ClockOfServer = Annotated[Clock, Depends(_clock)]
SettingsOfServer = Annotated[Settings, Depends(_settings)]
SignedIn = Annotated[CurrentSession, Depends(_signed_in)]


class ApiError(Exception):
    """Ends a request with this answer. `field` is the name of the wrong field; an answer 422 always has one."""

    def __init__(self, status: int, text: str, field: str | None = None):
        super().__init__(text)
        self.status = status
        self.text = text
        self.field = field


def no_answer(settings: Settings, what: str, error: BridgeError) -> ApiError:
    """The reviewer or GitHub gave no answer. `what` says what the server did not get."""
    return ApiError(502, f"{what}: {clean(settings, str(error))}")


def error_answer(status: int, text: str, field: str | None = None, headers: dict[str, str] | None = None):
    return JSONResponse({"error": {"text": text, "field": field}}, status, headers)


def _wrong_request(request: Request, error: RequestValidationError) -> JSONResponse:
    """Names the first problem. The full error of FastAPI holds the values, which can be passwords."""
    first = error.errors()[0]
    names = [str(part) for part in first["loc"][1:]]  # without "body", "query" or "path"
    field = None if first["type"] == "json_invalid" else ".".join(names) or None
    return error_answer(422, first["msg"], field)


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, lambda _, error: error_answer(error.status, error.text, error.field))
    app.add_exception_handler(HTTPException, lambda _, error: error_answer(
        error.status_code, error.detail, headers=error.headers))
    app.add_exception_handler(RequestValidationError, _wrong_request)
    app.add_exception_handler(Exception, lambda *_: error_answer(500, "The server failed"))
