"""The accounts of the team leads. The routes and the command `create-user` use these functions.

A function raises `ApiError` and saves nothing by itself: the caller commits."""
import re

import sqlalchemy as sa
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..clock import Clock
from ..db.models import Account, SignInSession
from ..web import ApiError

LOGIN = re.compile(r"[A-Za-z0-9._-]{3,32}")
SMALLEST_PASSWORD = 12

_hasher = PasswordHasher()  # Argon2id


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def password_matches(saved_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(saved_hash, password)
    except VerifyMismatchError:
        return False


def is_login(text: str) -> bool:
    return LOGIN.fullmatch(text) is not None


def find_account(session: Session, login: str) -> Account | None:
    """The account, locked until the end of the transaction, so that a sign-in and a block do not overlap."""
    if not is_login(login):
        return None
    return session.scalar(sa.select(Account).where(sa.func.lower(Account.login) == login.lower()).with_for_update())


def get_account(session: Session, login: str) -> Account:
    account = find_account(session, login)
    if account is None:
        raise ApiError(404, "There is no account with this login")
    return account


def check_new_password(password: str, field: str) -> None:
    if len(password) < SMALLEST_PASSWORD:
        raise ApiError(422, f"A password has at least {SMALLEST_PASSWORD} characters", field)


def create_account(session: Session, clock: Clock, login: str, password: str) -> Account:
    if not is_login(login):
        raise ApiError(422, "A login has 3 to 32 letters, digits, dots, hyphens or underscores", "login")
    check_new_password(password, "password")
    account = session.scalar(insert(Account).values(login=login, password_hash=hash_password(password),
                                                    created_at=clock()).on_conflict_do_nothing().returning(Account))
    if account is None:
        raise ApiError(409, "This login exists already", "login")
    return account


def end_sessions(session: Session, account: Account, but_not: str | None = None) -> None:
    """Ends the sessions of the account. `but_not` is the token hash of the one that goes on."""
    ended = sa.delete(SignInSession).where(SignInSession.account_id == account.id)
    if but_not is not None:
        ended = ended.where(SignInSession.token_hash != but_not)
    session.execute(ended)


def set_password(session: Session, account: Account, password: str, keep_session: str | None = None) -> None:
    check_new_password(password, "new_password")
    account.password_hash = hash_password(password)
    end_sessions(session, account, keep_session)
