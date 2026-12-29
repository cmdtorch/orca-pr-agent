"""The routes of the sign-in and of the accounts."""
from datetime import datetime
from typing import Annotated, Literal

import sqlalchemy as sa
from fastapi import APIRouter, Response
from pydantic import AfterValidator, BaseModel, SecretStr
from pydantic_core import PydanticCustomError

from ..db.models import Account, LogEntry
from ..web import ApiError, ClockOfServer, DbSession, SignedIn
from . import accounts, sign_in

router = APIRouter(prefix="/api/v1")

COOKIE_ATTRIBUTES = {"httponly": True, "secure": True, "samesite": "lax"}
COOKIE_SECONDS = 400 * 24 * 3600  # the longest that browsers allow. The server decides when a session ends


def _is_unicode(password: SecretStr) -> SecretStr:
    """JSON can hold half of a character, which has no bytes that could be hashed."""
    try:
        password.get_secret_value().encode()
    except UnicodeEncodeError:
        raise PydanticCustomError("not_unicode", "The password holds a broken character") from None
    return password


Password = Annotated[SecretStr, AfterValidator(_is_unicode)]


class Credentials(BaseModel):
    login: str
    password: Password


class SessionAnswer(BaseModel):
    login: str


class AccountAnswer(BaseModel):
    login: str
    state: Literal["active", "blocked"]
    last_sign_in_at: datetime | None


class NewPassword(BaseModel):
    new_password: Password


class OwnPassword(NewPassword):
    present_password: Password


def account_answer(account: Account) -> AccountAnswer:
    return AccountAnswer(login=account.login, state="blocked" if account.blocked_at else "active",
                         last_sign_in_at=account.last_sign_in_at)


@router.post("/session")
def start_session(body: Credentials, response: Response, session: DbSession, clock: ClockOfServer) -> SessionAnswer:
    account, token = sign_in.sign_in(session, clock, body.login, body.password.get_secret_value())
    response.set_cookie(sign_in.COOKIE, token, max_age=COOKIE_SECONDS, **COOKIE_ATTRIBUTES)
    return SessionAnswer(login=account.login)


@router.get("/session")
def read_session(me: SignedIn) -> SessionAnswer:
    return SessionAnswer(login=me.login)


@router.delete("/session", status_code=204)
def end_session(response: Response, session: DbSession, me: SignedIn) -> None:
    sign_in.sign_out(session, me)
    response.delete_cookie(sign_in.COOKIE, **COOKIE_ATTRIBUTES)


@router.put("/password", status_code=204)
def change_own_password(body: OwnPassword, session: DbSession, clock: ClockOfServer, me: SignedIn) -> None:
    account = accounts.get_account(session, me.login)
    if not accounts.password_matches(account.password_hash, body.present_password.get_secret_value()):
        raise ApiError(422, "The present password is wrong", "present_password")
    accounts.set_password(session, account, body.new_password.get_secret_value(), keep_session=me.token_hash)
    save(session, clock, me, f"The account {account.login} got a new password")


@router.get("/accounts")
def list_accounts(session: DbSession) -> list[AccountAnswer]:
    return [account_answer(account)
            for account in session.scalars(sa.select(Account).order_by(sa.func.lower(Account.login)))]


@router.post("/accounts", status_code=201)
def create_account(body: Credentials, session: DbSession, clock: ClockOfServer, me: SignedIn) -> AccountAnswer:
    account = accounts.create_account(session, clock, body.login, body.password.get_secret_value())
    save(session, clock, me, f"The account {account.login} was created")
    return account_answer(account)


@router.post("/accounts/{login}/block")
def block_account(login: str, session: DbSession, clock: ClockOfServer, me: SignedIn) -> AccountAnswer:
    account = accounts.get_account(session, login)
    if account.id == me.account_id:
        raise ApiError(409, "You cannot block your own account")
    account.blocked_at = account.blocked_at or clock()
    accounts.end_sessions(session, account)
    save(session, clock, me, f"The account {account.login} was blocked")
    return account_answer(account)


@router.post("/accounts/{login}/unblock")
def unblock_account(login: str, session: DbSession, clock: ClockOfServer, me: SignedIn) -> AccountAnswer:
    account = accounts.get_account(session, login)
    account.blocked_at = None
    save(session, clock, me, f"The account {account.login} was unblocked")
    return account_answer(account)


@router.put("/accounts/{login}/password", status_code=204)
def reset_password(login: str, body: NewPassword, session: DbSession, clock: ClockOfServer, me: SignedIn) -> None:
    account = accounts.get_account(session, login)
    if account.id == me.account_id:
        raise ApiError(422, "Your own password changes only with the present password", "present_password")
    accounts.set_password(session, account, body.new_password.get_secret_value())
    save(session, clock, me, f"The account {account.login} got a new password")


def save(session: DbSession, clock: ClockOfServer, me: SignedIn, text: str) -> None:
    """Saves the action of a team lead together with its log entry."""
    session.add(LogEntry(at=clock(), login=me.login, text=text))
    session.commit()
