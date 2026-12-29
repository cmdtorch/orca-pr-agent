"""The sessions and the limit of wrong passwords."""
import hashlib
import secrets
from datetime import datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session

from ..clock import Clock
from ..db.models import Account, SignInFailure, SignInSession
from ..web import ApiError, CurrentSession
from . import accounts

COOKIE = "session"
UNUSED = timedelta(days=7)  # a session ends after this time without a request
WRONG_PASSWORDS = 10  # so many within PAUSE stop the sign-in for PAUSE
PAUSE = timedelta(minutes=15)
LOCK = 7_202_604  # the first key of an advisory lock of PostgreSQL; the second one is the login

NO_ACCOUNT_HASH = accounts.hash_password(secrets.token_hex())  # an unknown login costs the same time as a known one


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def sign_in(session: Session, clock: Clock, login: str, password: str) -> tuple[Account, str]:
    """Starts a session and gives its token. It commits also when it refuses, because it counts the wrong passwords."""
    # A text that cannot be a login is never saved: all of them count as one.
    key = login.lower() if accounts.is_login(login) else ""
    # Parallel tries for one login go one after another, so that none of them passes the limit.
    session.execute(sa.select(sa.func.pg_advisory_xact_lock(LOCK, sa.func.hashtext(key))))
    now = clock()
    if is_paused(session, key, now):
        raise ApiError(429, "Too many attempts. Try again later")
    account = accounts.find_account(session, login)
    correct = accounts.password_matches(account.password_hash if account else NO_ACCOUNT_HASH, password)
    if account is None or account.blocked_at or not correct:
        # A blocked account counts too: without that, a missing 429 would say that the password is correct.
        session.add(SignInFailure(login=key, failed_at=now))
        session.execute(sa.delete(SignInFailure).where(SignInFailure.failed_at < now - 2 * PAUSE))
        session.commit()
        raise ApiError(401, "Wrong login or password")
    token = secrets.token_urlsafe(32)
    session.execute(sa.delete(SignInSession).where(SignInSession.last_used_at <= now - UNUSED))
    session.add(SignInSession(token_hash=hash_token(token), account_id=account.id, created_at=now, last_used_at=now))
    account.last_sign_in_at = now
    session.commit()
    return account, token


def is_paused(session: Session, key: str, now: datetime) -> bool:
    """Whether the last ten wrong passwords came within 15 minutes, and the tenth less than 15 minutes ago. Refused
    tries are not saved, so the last one is always the tenth."""
    times = session.scalars(sa.select(SignInFailure.failed_at).where(SignInFailure.login == key)
                            .order_by(SignInFailure.failed_at.desc()).limit(WRONG_PASSWORDS)).all()
    return len(times) == WRONG_PASSWORDS and times[0] - times[-1] < PAUSE and now - times[0] < PAUSE


def use_session(engine: sa.Engine, clock: Clock, token: str) -> CurrentSession | None:
    """The account of a valid session. The time of the last request moves on."""
    now, token_hash = clock(), hash_token(token)
    with engine.begin() as connection:
        account = connection.execute(
            sa.update(SignInSession).values(last_used_at=now)
            .where(SignInSession.token_hash == token_hash, SignInSession.last_used_at > now - UNUSED,
                   SignInSession.account_id == Account.id, Account.blocked_at.is_(None))
            .returning(Account.id, Account.login)).one_or_none()
    return account and CurrentSession(account.id, account.login, token_hash)


def sign_out(session: Session, current: CurrentSession) -> None:
    session.execute(sa.delete(SignInSession).where(SignInSession.token_hash == current.token_hash))
    session.commit()
