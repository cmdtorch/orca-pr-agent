"""Fixtures of the server tests: embedded PostgreSQL and Redis on Unix sockets, and a clock that the test steers."""
import contextlib
import uuid
from datetime import UTC, datetime, timedelta

import pixeltable_pgserver
import pytest
import redislite
import sqlalchemy as sa
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from platform_api.app import create_app
from platform_api.db.engine import new_engine
from platform_api.db.migrate import migrate
from platform_api.db.models import Account, Base
from platform_api.settings import load_settings
from sqlalchemy.orm import Session


class SteeredClock:
    """A `Clock` that moves only when the test says so."""

    def __init__(self):
        self.time = datetime(2026, 1, 10, 12, tzinfo=UTC)

    def __call__(self):
        return self.time

    def advance(self, **duration):
        """`clock.advance(minutes=5)`: takes the arguments of `timedelta`."""
        self.time += timedelta(**duration)


@pytest.fixture
def clock():
    return SteeredClock()


@contextlib.contextmanager
def new_database(server_url):
    """The address of a new empty database, which is removed at the end."""
    name = f"test_{uuid.uuid4().hex}"
    server = sa.create_engine(server_url, isolation_level="AUTOCOMMIT")
    try:
        with server.connect() as connection:
            connection.execute(sa.text(f"CREATE DATABASE {name}"))
        yield server_url.set(database=name)
        with server.connect() as connection:
            connection.execute(sa.text(f"DROP DATABASE {name} WITH (FORCE)"))
    finally:
        server.dispose()


@pytest.fixture(scope="session")
def postgres_url(tmp_path_factory):
    """The address of the PostgreSQL server of this test run. Tests use `database_url` or `empty_database_url`."""
    server = pixeltable_pgserver.get_server(tmp_path_factory.mktemp("postgres"), cleanup_mode="delete")
    yield sa.make_url(server.get_uri()).set(drivername="postgresql+psycopg")
    server.cleanup()


@pytest.fixture(scope="session")
def database_url(postgres_url):
    """The address of the one database of this test run, with the current structure. Nothing cleans it: a test that
    writes rows takes `engine`, `session` or `settings`."""
    with new_database(postgres_url) as url:
        engine = new_engine(url)
        migrate(engine)
        engine.dispose()
        yield url


@pytest.fixture
def engine(database_url):
    """The database of this test run with all tables empty. Code that opens its own connections takes this engine."""
    engine = new_engine(database_url)
    with engine.begin() as connection:
        connection.execute(sa.text("SET LOCAL lock_timeout = '10s'"))  # an earlier test left a transaction open
        connection.execute(sa.text(f"TRUNCATE {', '.join(Base.metadata.tables)} RESTART IDENTITY"))
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    """A session on the empty tables. The code under test sees the rows of the test only after `session.commit()`, and
    the test sees changes of other connections after `session.commit()` or `session.expire_all()`."""
    with Session(engine) as session:
        yield session


@pytest.fixture
def empty_database_url(postgres_url):
    """The address of a database of this test only, for a test that changes the structure."""
    with new_database(postgres_url) as url:
        yield url


@pytest.fixture(scope="session")
def redis_server():
    server = redislite.Redis()
    yield server
    server.shutdown()


@pytest.fixture
def redis_url(redis_server):
    """The address of the Redis of this test run, empty at the start of each test."""
    redis_server.flushall()
    return f"unix://{redis_server.socket_file}"


@pytest.fixture
def required_environment(tmp_path):
    """The environment variables with only the required settings. A test changes its own copy."""
    key = tmp_path / "app.pem"
    key.write_text("private key of the test")
    return {
        "GITHUB_APP_ID": "12345",
        "GITHUB_APP_KEY_FILE": str(key),
        "GITHUB_WEBHOOK_SECRET": "webhook-secret-of-the-test",
        "POSTGRES_PASSWORD": "database-password-of-the-test",
        "CLAUDE_CODE_OAUTH_TOKEN": "model-token-of-the-test",
        "PUBLIC_URL": "https://reviews.example.com",
    }


@pytest.fixture
def environment(required_environment, engine, redis_url, tmp_path):
    """The environment variables of a server that uses the PostgreSQL and the Redis of this test run, both empty. It
    has no web interface, whether `apps/web` was built or not."""
    return required_environment | {
        "POSTGRES_HOST": engine.url.query["host"],
        "POSTGRES_USER": engine.url.username,
        "POSTGRES_DB": engine.url.database,
        "REDIS_URL": redis_url,
        "WEB_FILES": str(tmp_path / "no-web-files"),
    }


@pytest.fixture
def settings(environment):
    return load_settings(environment)


@pytest.fixture
def app(settings, engine, clock):
    """The server with the database of this test run and the steered clock."""
    return create_app(settings, engine, clock)


@pytest.fixture
def browser(app, settings):
    """`browser()`: a new client of the server that is not signed in and sends the right `Origin`, as the browser of a
    team lead does."""
    return lambda: TestClient(app, base_url=settings.public_url, headers={"Origin": settings.public_url})


@pytest.fixture
def add_account(session, clock):
    """`add_account("boris")`: saves an active account. Its password is `password-of-boris`."""
    def add(login):
        account = Account(login=login, password_hash=PasswordHasher().hash(f"password-of-{login}"), created_at=clock())
        session.add(account)
        session.commit()
        return account
    return add


@pytest.fixture
def sign_in(browser, add_account):
    """`sign_in("boris")`: creates the account and gives a client with a session of it."""
    def sign_in(login):
        add_account(login)
        client = browser()
        answer = client.post("/api/v1/session", json={"login": login, "password": f"password-of-{login}"})
        assert answer.status_code == 200, answer.text
        return client
    return sign_in


@pytest.fixture
def client(sign_in):
    """A client with a session of the team lead `anna`."""
    return sign_in("anna")
