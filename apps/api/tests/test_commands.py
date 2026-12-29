"""The commands of the product as real processes: `python -m platform_api <command>`."""
import os
import pty
import socket
import subprocess
import sys
import time
from textwrap import dedent

import httpx2 as httpx
import pytest
import sqlalchemy as sa
from alembic import command
from alembic.script import ScriptDirectory
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from platform_api.app import create_app
from platform_api.db import migrate
from platform_api.db.engine import new_engine
from platform_api.db.models import Account, LogEntry

PASSWORD = "twelve-chars"


def run(environment, *arguments, text=""):
    return subprocess.run([sys.executable, "-m", "platform_api", *arguments], env=environment, input=text,
                          capture_output=True, text=True, timeout=60)


def signs_in(client, login, password):
    status = client.post("/api/v1/session", json={"login": login, "password": password}).status_code
    assert status in (200, 401)
    return status == 200


@pytest.fixture
def port():
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        return free.getsockname()[1]


@pytest.fixture
def empty_environment(environment, empty_database_url):
    """The environment of a server whose database has no tables yet."""
    return environment | {"POSTGRES_DB": empty_database_url.database}


# The first account


# @scenario user-access :: First account
def test_the_command_creates_an_account(environment, browser, session):
    done = run(environment, "create-user", "anna", text=f"{PASSWORD}\n")
    assert (done.returncode, done.stdout, done.stderr) == (0, "The account anna was created\n", "")
    assert signs_in(browser(), "anna", PASSWORD)
    entry = session.scalars(sa.select(LogEntry)).one()
    assert (entry.login, entry.text) == (None, "The account anna was created with the command on the server")


@pytest.mark.parametrize("second, code, last_line", [
    (PASSWORD, 0, b"The account anna was created"),
    ("twelve-chars-2", 1, b"The account anna was not created. The two passwords are different")])
def test_the_command_asks_for_the_password_in_a_terminal(environment, session, second, code, last_line):
    """The password is asked twice and is not shown."""
    ours, theirs = pty.openpty()
    process = subprocess.Popen([sys.executable, "-m", "platform_api", "create-user", "anna"], env=environment,
                               stdin=theirs, stdout=theirs, stderr=theirs, start_new_session=True)
    os.close(theirs)
    output = b""

    def read_until(text):
        nonlocal output
        seen = b""
        while text not in seen:
            seen += os.read(ours, 1000)
        output += seen

    for prompt, password in ((b"Password: ", PASSWORD), (b"The same password again: ", second)):
        read_until(prompt)
        os.write(ours, f"{password}\n".encode())
    read_until(last_line)
    assert process.wait(10) == code
    os.close(ours)
    assert PASSWORD.encode() not in output
    assert session.scalars(sa.select(Account.login)).all() == (["anna"] if code == 0 else [])


# @scenario user-access :: Login exists already
def test_the_command_does_not_change_an_account(environment, add_account, browser, session):
    add_account("anna")
    done = run(environment, "create-user", "Anna", text=f"{PASSWORD}\n")
    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr == "The account Anna was not created. This login exists already\n"
    assert session.scalars(sa.select(Account.login)).all() == ["anna"]
    assert signs_in(browser(), "anna", "password-of-anna")
    assert not signs_in(browser(), "anna", PASSWORD)


# @scenario user-access :: Short password in the command
def test_the_command_needs_a_long_password(environment, session):
    done = run(environment, "create-user", "anna", text="eleven-char\n")
    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr == "The account anna was not created. A password has at least 12 characters\n"
    assert session.scalars(sa.select(Account)).all() == []


# @scenario user-access :: No account yet
def test_nobody_can_sign_in_before_the_first_account(browser):
    answer = browser().post("/api/v1/session", json={"login": "anna", "password": PASSWORD})
    assert (answer.status_code, answer.json()["error"]["text"]) == (401, "Wrong login or password")


def test_the_command_before_the_first_start_of_the_server(empty_environment):
    done = run(empty_environment, "create-user", "anna", text=f"{PASSWORD}\n")
    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr == ("The account anna was not created. The database does not have the current version. "
                           "Start the server first\n")


# The server


def test_the_server_prepares_the_database_and_listens(empty_environment, port, settings):
    process = subprocess.Popen([sys.executable, "-m", "platform_api", "api", "--port", str(port)],
                               env=empty_environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        client = httpx.Client(base_url=f"http://127.0.0.1:{port}", headers={"Origin": settings.public_url})
        end = time.monotonic() + 30
        while True:
            try:
                client.get("/health")
                break
            except httpx.ConnectError:
                assert process.poll() is None and time.monotonic() < end, "The server does not listen"
                time.sleep(0.1)
        assert not signs_in(client, "anna", PASSWORD)
        assert run(empty_environment, "create-user", "anna", text=f"{PASSWORD}\n").returncode == 0
        assert signs_in(client, "anna", PASSWORD)
    finally:
        process.terminate()
        output = process.communicate(timeout=20)[0]
    assert PASSWORD not in output


def refused_start(environment, port):
    """The output of a server that must end before it listens."""
    done = run(environment, "api", "--port", str(port))
    assert (done.returncode, done.stdout) == (1, "")
    assert "Uvicorn running" not in done.stderr
    return done.stderr


# @scenario installation :: Missing required setting
def test_the_server_does_not_start_without_a_setting(environment, port):
    del environment["GITHUB_WEBHOOK_SECRET"]
    assert refused_start(environment, port) == (
        "The server does not start. Required setting is missing: GITHUB_WEBHOOK_SECRET\n")


# @scenario installation :: Key file cannot be read
def test_the_server_does_not_start_without_the_key_file(environment, port, tmp_path):
    path = tmp_path / "missing.pem"
    assert refused_start(environment | {"GITHUB_APP_KEY_FILE": str(path)}, port) == (
        f"The server does not start. GITHUB_APP_KEY_FILE cannot be read: {path}: No such file or directory\n")


# @scenario installation :: Change of the database fails
def test_the_server_does_not_listen_after_a_failed_change(empty_environment, empty_database_url, port):
    """A table is in the way of the first migration, after the migration has created others."""
    engine = new_engine(empty_database_url)
    with engine.begin() as connection:
        connection.execute(sa.text("CREATE TABLE worker_heartbeat (mine text)"))
    output = refused_start(empty_environment, port)
    assert output.startswith("The server does not start. The change of the database failed: ")
    assert 'relation "worker_heartbeat" already exists' in output
    assert sa.inspect(engine).get_table_names() == ["worker_heartbeat"]
    engine.dispose()


# @scenario installation :: Update
def test_an_account_signs_in_after_an_update(empty_database_url, settings, clock, tmp_path, monkeypatch):
    engine = new_engine(empty_database_url)
    with engine.begin() as connection:
        command.upgrade(migrate.alembic_config(connection), "0001")
    with engine.begin() as connection:
        connection.execute(sa.text("INSERT INTO accounts (login, password_hash, created_at) VALUES ('anna', :hash, "
                                   "now())"), {"hash": PasswordHasher().hash(PASSWORD)})
    monkeypatch.setattr(migrate, "VERSIONS", [*migrate.VERSIONS, tmp_path])
    before = ScriptDirectory.from_config(migrate.alembic_config()).get_current_head()
    (tmp_path / "update.py").write_text(dedent(f"""\
        import sqlalchemy as sa
        from alembic import op

        revision, down_revision = "update", {before!r}


        def upgrade():
            op.add_column("accounts", sa.Column("extra", sa.Text, nullable=False, server_default="new"))
        """))

    migrate.migrate_or_exit(engine)

    with engine.connect() as connection:
        assert connection.scalar(sa.text("SELECT extra FROM accounts")) == "new"  # the update really happened
    client = TestClient(create_app(settings, engine, clock), base_url=settings.public_url,
                        headers={"Origin": settings.public_url})
    assert signs_in(client, "anna", PASSWORD)
    assert [account["login"] for account in client.get("/api/v1/accounts").json()] == ["anna"]
    engine.dispose()
