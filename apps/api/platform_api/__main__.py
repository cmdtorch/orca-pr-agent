"""The commands of the product: `python -m platform_api <command>`.

A new command is a function that takes the settings, the engine and the arguments, and a parser in `main`.
"""
import argparse
import getpass
import sys

import sqlalchemy as sa
import uvicorn
from sqlalchemy.orm import Session

from .access.accounts import create_account
from .app import create_app
from .clock import utc_now
from .db.engine import new_engine
from .db.migrate import is_current, migrate_or_exit
from .db.models import LogEntry
from .settings import Settings, settings_or_exit
from .web import ApiError
from .worker.commands import run_scheduler, run_worker


def serve_api(settings: Settings, engine: sa.Engine, arguments: argparse.Namespace) -> None:
    migrate_or_exit(engine, *settings.secrets)
    uvicorn.run(create_app(settings, engine), host=arguments.host, port=arguments.port)


def work(settings: Settings, engine: sa.Engine, arguments: argparse.Namespace) -> None:
    run_worker(settings, engine)


def schedule(settings: Settings, engine: sa.Engine, arguments: argparse.Namespace) -> None:
    run_scheduler(settings, engine)


def create_user(settings: Settings, engine: sa.Engine, arguments: argparse.Namespace) -> None:
    def refuse(reason: str):
        sys.exit(f"The account {arguments.login} was not created. {reason}")

    try:
        if not is_current(engine):
            refuse("The database does not have the current version. Start the server first")
    except sa.exc.OperationalError:
        refuse("The database does not answer")
    password = ask_password()
    if password is None:
        refuse("The two passwords are different")
    try:
        with Session(engine) as session:
            login = create_account(session, utc_now, arguments.login, password).login
            session.add(LogEntry(at=utc_now(), text=f"The account {login} was created with the command on the server"))
            session.commit()
    except ApiError as error:
        refuse(error.text)
    print(f"The account {login} was created")


def ask_password() -> str | None:
    """Asks twice in a terminal, and gives nothing when the answers differ. Without a terminal the password is the
    first line of the input: `echo "$PASSWORD" | python -m platform_api create-user anna`."""
    if not sys.stdin.isatty():
        return sys.stdin.readline().rstrip("\r\n")
    password = getpass.getpass("Password: ")
    return password if getpass.getpass("The same password again: ") == password else None


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m platform_api")
    commands = parser.add_subparsers(required=True, metavar="command")

    api = commands.add_parser("api", help="change the database to the current version and serve the API")
    api.add_argument("--host", default="127.0.0.1", help="0.0.0.0 inside a container (default: %(default)s)")
    api.add_argument("--port", type=int, default=8000, help="(default: %(default)s)")
    api.set_defaults(run=serve_api)

    worker = commands.add_parser("worker", help="run the reviews of the queue; only one worker may run")
    worker.set_defaults(run=work)

    scheduler = commands.add_parser("scheduler", help="start the work that has a fixed time")
    scheduler.set_defaults(run=schedule)

    user = commands.add_parser("create-user", help="create the account of a team lead; asks for the password")
    user.add_argument("login")
    user.set_defaults(run=create_user)

    arguments = parser.parse_args()
    settings = settings_or_exit()
    arguments.run(settings, new_engine(settings.database_url), arguments)


if __name__ == "__main__":
    main()
