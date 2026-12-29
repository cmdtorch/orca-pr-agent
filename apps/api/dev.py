"""Starts the product without Docker, for development and browser tests: `uv run python apps/api/dev.py`.

The API, the worker and the scheduler are the real ones. Redis is embedded. GitHub and the model are the stub of the
tests, so nothing here can reach the real ones. PostgreSQL is the one of DEV_DATABASE_URL, from the environment or from
`apps/api/.env`; when it is empty or missing an embedded one starts, which is removed at the end.
"""
import argparse
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping
from contextlib import ExitStack, suppress
from pathlib import Path

import psutil
import redislite
import sqlalchemy as sa
from platform_api.access.accounts import create_account, find_account
from platform_api.clock import utc_now
from platform_api.db.engine import new_engine
from platform_api.db.migrate import migrate_or_exit
from platform_api.db.models import Base
from platform_api.masking import mask_secrets
from platform_api.settings import Settings, load_settings
from platform_api.web import ApiError
from sqlalchemy.orm import Session

HERE = Path(__file__).resolve().parent
ADDRESS = "DEV_DATABASE_URL"
PASSED_ON = ("PATH", "HOME", "LANG", "LC_ALL", "TZ")  # the processes get nothing else of the developer's environment
LONGEST_STOP = 15  # seconds; the worker gives its reviewers 5
TABLES = """
    SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE c.relkind IN ('r', 'p', 'f') AND n.nspname <> 'information_schema' AND n.nspname NOT LIKE 'pg\\_%'"""


def database_address(environ: Mapping[str, str], file: Path = HERE / ".env") -> str:
    """The address, or nothing for the embedded database. The environment is stronger than the file, also when empty."""
    if ADDRESS in environ:
        return environ[ADDRESS]
    for line in file.read_text().splitlines() if file.exists() else ():
        name, _, value = line.partition("=")
        if name.strip() == ADDRESS:
            return value.strip().strip("'\"")
    return ""


def database_settings(address: str) -> dict[str, str]:
    """The address as settings of the server. No text of a refusal holds a part of the address: a password with a
    character that is not encoded can be in every part of it."""
    def refuse(reason: str):
        sys.exit(f"{ADDRESS} cannot be used. {reason}")

    try:
        url = sa.make_url(address)
    except (sa.exc.ArgumentError, ValueError):
        url = None
    if url is None or "@" in (url.host or ""):
        refuse("It is not a valid address. Special characters of the password must be encoded, for example @ as %40")
    if url.get_backend_name() != "postgresql":
        refuse("It must begin with postgresql://")
    if url.port not in (None, 5432):
        refuse("The port must be 5432: the server has no setting for another one")
    if unknown := sorted(url.query.keys() - {"host"}):
        refuse(f"The server has no setting for: {', '.join(unknown)}")
    host = url.host or url.query.get("host")  # the second one is the folder of a Unix socket
    if not (url.username and url.password and host and url.database):
        refuse("It needs a user, a password, a host and a database")
    return {"POSTGRES_HOST": host, "POSTGRES_USER": url.username, "POSTGRES_PASSWORD": url.password,
            "POSTGRES_DB": url.database}


def embedded_database(folder: Path, at_end: ExitStack) -> dict[str, str]:
    import pixeltable_pgserver  # not needed with a given database
    server = pixeltable_pgserver.get_server(folder / "postgres", cleanup_mode="delete")
    at_end.callback(server.cleanup)
    url = sa.make_url(server.get_uri())
    return {"POSTGRES_HOST": url.query["host"], "POSTGRES_USER": url.username, "POSTGRES_PASSWORD": "development",
            "POSTGRES_DB": url.database}


def stub_reviewer(folder: Path) -> Path:
    """The folder as `worker_support.Reviewer` in the tests makes it: the stub finds its files next to itself."""
    stub, reviewer = HERE / "tests" / "stub_bridge.py", folder.resolve() / "bridge.py"
    if reviewer.exists() and reviewer.read_bytes() != stub.read_bytes():
        sys.exit(f"{folder} holds another bridge.py. Give the stub a folder of its own")
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy(stub, reviewer)
    return reviewer


def empty_tables(engine: sa.Engine) -> None:
    """Empties the tables of the product. It changes nothing when the database holds any other table."""
    with engine.begin() as connection:
        connection.execute(sa.text("SET LOCAL lock_timeout = '10s'"))  # another process still uses the tables
        schema = connection.scalar(sa.select(sa.func.current_schema()))
        found = {tuple(row) for row in connection.execute(sa.text(TABLES))}
        ours = found & {(schema, name) for name in Base.metadata.tables}
        if foreign := sorted(found - ours - {(schema, "alembic_version")}):
            sys.exit("--empty is refused: the database holds tables of another application: "
                     + ", ".join(map(".".join, foreign)))
        if ours:
            quote = engine.dialect.identifier_preparer.quote
            names = ", ".join(f"{quote(schema)}.{quote(name)}" for schema, name in sorted(ours))
            connection.execute(sa.text(f"TRUNCATE {names} RESTART IDENTITY"))


def add_account(engine: sa.Engine, login: str, password: str) -> None:
    with Session(engine) as session:
        if find_account(session, login):
            return print(f"The account {login} exists already. It keeps its password")
        try:
            create_account(session, utc_now, login, password)
        except ApiError as error:
            sys.exit(f"The account {login} was not created. {error.text} (DEV_PASSWORD)")
        session.commit()
    print(f"The account {login} was created")


def prepare_database(settings: Settings, arguments: argparse.Namespace) -> None:
    engine = new_engine(settings.database_url)
    try:
        if arguments.empty:
            empty_tables(engine)
        if arguments.account:
            migrate_or_exit(engine, *settings.secrets)  # the API does the same, but the account must not wait for it
            add_account(engine, arguments.account, os.environ.get("DEV_PASSWORD", ""))
    except sa.exc.SQLAlchemyError as error:
        sys.exit(f"The database cannot be prepared: {mask_secrets(str(error), *settings.secrets)}")
    finally:
        engine.dispose()


def stop(parts: dict[str, subprocess.Popen], reviewer: Path) -> None:
    for part in parts.values():
        part.terminate()
    end = time.monotonic() + LONGEST_STOP
    for part in parts.values():
        try:
            part.wait(max(0, end - time.monotonic()))
        except subprocess.TimeoutExpired:
            part.kill()
            part.wait()
    for process in psutil.process_iter(["cmdline"]):  # reviewers of a part that could not clean up
        if str(reviewer) in (process.info["cmdline"] or ()):
            with suppress(psutil.NoSuchProcess):
                process.kill()


def run(arguments: argparse.Namespace, folder: Path, at_end: ExitStack, stopping: list) -> None:
    reviewer = stub_reviewer(arguments.reviewer_folder or folder / "reviewer")
    address = database_address(os.environ)
    database = database_settings(address) if address else embedded_database(folder, at_end)
    print(f"The database is {f'the one of {ADDRESS}' if address else 'an embedded one, which is removed at the end'}")
    redis = redislite.Redis()
    at_end.callback(redis.shutdown, nosave=True)
    key = folder / "app.pem"
    key.write_text("not a key")
    environment = {name: os.environ[name] for name in PASSED_ON if name in os.environ} | database | {
        "TMPDIR": str(folder), "REDIS_URL": f"unix://{redis.socket_file}", "REVIEWER_PATH": str(reviewer),
        "PUBLIC_URL": f"http://127.0.0.1:{arguments.port}", "GITHUB_APP_ID": "1", "GITHUB_APP_KEY_FILE": str(key),
        "GITHUB_WEBHOOK_SECRET": "development", "CLAUDE_CODE_OAUTH_TOKEN": "development"}
    if not stopping:
        prepare_database(load_settings(environment), arguments)

    parts: dict[str, subprocess.Popen] = {}
    at_end.callback(stop, parts, reviewer)
    for name, *options in (["api", "--port", str(arguments.port)], ["worker"], ["scheduler"]):
        if not stopping:  # a session of its own: Ctrl+C reaches only this process, which stops the parts in order
            parts[name] = subprocess.Popen([sys.executable, "-m", "platform_api", name, *options], env=environment,
                                           stdin=subprocess.DEVNULL, start_new_session=True)
    print(f"The product starts at http://127.0.0.1:{arguments.port}/health. Ctrl+C stops it", flush=True)
    while not stopping:
        for name, part in parts.items():
            if part.poll() is not None:
                sys.exit(f"The {name} has ended with the code {part.returncode}. The other parts stop too")
        time.sleep(0.2)


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the product without Docker, with stubs of GitHub and the model")
    parser.add_argument("--port", type=int, default=8000, help="(default: %(default)s)")
    parser.add_argument("--empty", action="store_true", help="first empty all tables of the product")
    parser.add_argument("--account", metavar="LOGIN", help="create this account with the password of DEV_PASSWORD")
    parser.add_argument("--reviewer-folder", type=Path, metavar="PATH", help="the files that steer the stub reviewer")
    arguments = parser.parse_args()
    for name in [name for name in os.environ if name.startswith("PG")]:
        del os.environ[name]  # PGPORT or PGHOSTADDR would lead `--empty` to another server

    stopping: list[int] = []  # the signals only set it, so that they never interrupt a start or the end
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, lambda number, frame: stopping.append(number))
    with tempfile.TemporaryDirectory(prefix="dev-") as folder, ExitStack() as at_end:
        tempfile.tempdir = folder  # redislite leaves its files behind
        run(arguments, Path(folder), at_end, stopping)


if __name__ == "__main__":
    main()
