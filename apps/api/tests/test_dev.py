"""The product without Docker: `python apps/api/dev.py`. Every start here says which database it takes, so none of them
reads `apps/api/.env`: that file can hold the address of a real server."""
import os
import runpy
import signal
import subprocess
import sys
from pathlib import Path

import httpx2 as httpx
import psutil
import pytest
import sqlalchemy as sa
from platform_api.db.engine import new_engine
from platform_api.db.migrate import migrate
from platform_api.db.models import Account, LogEntry, Repository
from test_commands import PASSWORD, port, signs_in  # noqa: F401
from test_installation import ALL_WORK, healthy
from worker_support import Reviewer, until

DEV = Path(__file__).resolve().parents[1] / "dev.py"
SECRET = "p4ss-of-the-database"


def address(url):
    """What a developer writes into DEV_DATABASE_URL. The embedded server accepts every password."""
    return url.set(password=SECRET).render_as_string(hide_password=False)


class Dev:
    """A started dev.py. All that it starts knows its folder for temporary files, and so the test finds it."""

    def __init__(self, folder, port, database, arguments):
        self.temporary, self.log, self.port = folder / "t", folder / "dev.log", port
        self.temporary.mkdir(exist_ok=True)
        environment = {
            "PATH": os.environ["PATH"], "HOME": str(folder), "TMPDIR": str(self.temporary), "DEV_PASSWORD": PASSWORD,
            "DEV_DATABASE_URL": database, "PGPORT": "1", "GITHUB_APP_ID": "real", "CLAUDE_CODE_OAUTH_TOKEN": "real",
            "REVIEWER_PATH": "/real/bridge.py"}
        with self.log.open("w") as log:
            self.process = subprocess.Popen([sys.executable, str(DEV), "--port", str(port), *arguments],
                                            env=environment, stdout=log, stderr=log, start_new_session=True)

    @property
    def output(self):
        return self.log.read_text()

    @property
    def client(self):
        url = f"http://127.0.0.1:{self.port}"
        return httpx.Client(base_url=url, headers={"Origin": url}, timeout=30)

    def works(self):
        with self.client as client:
            assert healthy(client, 60, lambda: self.process.poll() is None or pytest.fail(self.output)) == ALL_WORK

    def processes(self):
        """The command lines of all its processes, by id."""
        found = {}
        for process in psutil.process_iter():
            try:
                command, values = process.cmdline(), process.environ().values()
            except psutil.Error:
                continue
            if any(str(self.temporary) in text for text in (*command, *values)):
                found[process.pid] = " ".join(command)
        return found

    def ended(self):
        """Its exit code, after the check that nothing is left and that no password was shown."""
        code = self.process.wait(40)
        assert (self.processes(), list(self.temporary.iterdir())) == ({}, []), self.output
        assert SECRET not in self.output and PASSWORD not in self.output
        return code

    def stop(self, number=signal.SIGTERM):
        self.process.send_signal(number)
        return self.ended()


@pytest.fixture
def start(tmp_path, port):
    """`start(database, "--empty")`: an empty `database` is the embedded one."""
    started = []

    def start(database, *arguments):
        started.append(Dev(tmp_path, port, database, arguments))
        return started[-1]

    yield start
    for dev in started:
        dev.process.kill()
        dev.process.wait()
        for pid in dev.processes():
            psutil.Process(pid).kill()


@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGINT, signal.SIGHUP])
def test_it_starts_the_product_and_ends_all_of_it(start, number):
    dev = start("", "--account", "anna")
    dev.works()
    with dev.client as client:
        assert signs_in(client, "anna", PASSWORD)
        assert not signs_in(client, "anna", f"{PASSWORD}-2")
    until(lambda: any("bridge.py repos" in command for command in dev.processes().values()))
    commands = " | ".join(dev.processes().values())
    for part in ("platform_api api", "platform_api worker", "platform_api scheduler", "postgres", "redis"):
        assert part in commands
    assert PASSWORD not in commands
    assert dev.stop(number) == 0


@pytest.mark.parametrize("part", ["api", "worker", "scheduler"])
def test_it_ends_when_a_part_ends(start, part):
    """A killed worker cannot end its reviewer."""
    dev = start("")
    dev.works()
    until(lambda: any("bridge.py repos" in command for command in dev.processes().values()))
    [pid] = [pid for pid, command in dev.processes().items() if f"platform_api {part}" in command]
    os.kill(pid, signal.SIGKILL)
    assert dev.ended() == 1
    assert f"The {part} has ended" in dev.output


def test_it_keeps_the_data_and_the_account(start, engine, session, add_account):
    add_account("anna")
    dev = start(address(engine.url), "--account", "Anna")
    dev.works()
    with dev.client as client:
        assert signs_in(client, "anna", "password-of-anna")
        assert not signs_in(client, "anna", PASSWORD)
    assert dev.stop() == 0
    assert session.scalars(sa.select(Account.login)).all() == ["anna"]


def test_empty_removes_the_data(start, engine, session, add_account, clock):
    add_account("anna")
    session.add_all([Repository(name="acme/shop", installed_at=clock()), LogEntry(at=clock(), text="An old entry")])
    session.commit()
    dev = start(address(engine.url), "--empty", "--account", "boris")
    dev.works()
    assert dev.stop() == 0
    assert session.execute(sa.select(Account.id, Account.login)).all() == [(1, "boris")]
    assert session.scalars(sa.select(Repository)).all() == []
    assert "An old entry" not in session.scalars(sa.select(LogEntry.text)).all()


def test_empty_accepts_a_database_without_tables(start, empty_database_url):
    dev = start(address(empty_database_url), "--empty")
    dev.works()
    assert dev.stop() == 0


@pytest.mark.parametrize("table", ["public.invoices", "other.accounts"])
def test_empty_refuses_the_database_of_another_application(start, empty_database_url, table):
    engine = new_engine(empty_database_url)
    migrate(engine)
    with engine.begin() as connection:
        connection.execute(sa.text("CREATE SCHEMA other"))
        connection.execute(sa.text(f"CREATE TABLE {table} (id integer)"))
        connection.execute(sa.text(
            "INSERT INTO accounts (login, password_hash, created_at) VALUES ('anna', '', now())"))
    dev = start(address(empty_database_url), "--empty")
    assert dev.ended() == 1
    assert f"--empty is refused: the database holds tables of another application: {table}" in dev.output
    with engine.connect() as connection:
        assert connection.scalars(sa.text("SELECT login FROM public.accounts")).all() == ["anna"]
    engine.dispose()


@pytest.mark.parametrize("database, text", [
    (f"postgresql://dev:{SECRET}@127.0.0.1:5433/dev", "The port must be 5432"),
    (f"postgresql://dev:{SECRET}@127.0.0.1:{SECRET}/dev", "It is not a valid address"),
    (f"postgresql://dev:x@{SECRET}@127.0.0.1/dev", "It is not a valid address"),
    (f"mysql://dev:{SECRET}@127.0.0.1/dev", "It must begin with postgresql://"),
    (f"postgresql://dev:{SECRET}@127.0.0.1/dev?sslmode=require", "The server has no setting for: sslmode"),
    (f"postgresql://dev:{SECRET}@127.0.0.1", "It needs a user, a password, a host and a database"),
    ("postgresql://dev@127.0.0.1/dev", "It needs a user, a password, a host and a database")])
def test_it_refuses_a_wrong_address(start, database, text):
    dev = start(database)
    assert dev.ended() == 1
    assert dev.output.startswith(f"DEV_DATABASE_URL cannot be used. {text}")


def test_a_database_that_does_not_answer(start, tmp_path):
    dev = start(f"postgresql://dev:{SECRET}@/dev?host={tmp_path}", "--empty")
    assert dev.ended() == 1
    assert "The database cannot be prepared" in dev.output and "Traceback" not in dev.output


def test_the_address_comes_from_the_environment_or_the_file(tmp_path):
    find = runpy.run_path(str(DEV))["database_address"]
    file = tmp_path / ".env"
    assert find({}, file) == ""
    file.write_text("# The database\nOTHER=1\nDEV_DATABASE_URL='postgresql://in-the-file'\n")
    assert find({}, file) == "postgresql://in-the-file"
    assert find({"DEV_DATABASE_URL": "postgresql://given"}, file) == "postgresql://given"
    assert find({"DEV_DATABASE_URL": ""}, file) == ""


def test_a_test_can_steer_the_reviewer(start, tmp_path):
    """The worker asks only the stub, and nothing of the environment of the developer reaches it."""
    reviewer = Reviewer(tmp_path / "reviewer")
    reviewer.repositories("acme/shop")
    dev = start("", "--reviewer-folder", str(reviewer.folder))
    dev.works()
    until(lambda: reviewer.calls("select"))
    assert dev.stop() == 0
    [call] = reviewer.calls("repos")
    assert "real" not in (call["environment"]["GITHUB_APP_ID"], call["environment"]["CLAUDE_CODE_OAUTH_TOKEN"])


def test_it_never_replaces_the_real_reviewer(start, tmp_path):
    real = tmp_path / "bridge.py"
    real.write_text("the real one")
    dev = start("", "--reviewer-folder", str(tmp_path))
    assert dev.ended() == 1
    assert "holds another bridge.py" in dev.output
    assert real.read_text() == "the real one"
