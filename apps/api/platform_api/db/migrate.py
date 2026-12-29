"""Changes the structure of the database at the start of a new version.

A new migration is a file `migrations/versions/000N_<name>.py` with `down_revision` of the one before it. All pending
migrations run in one transaction, so a migration must not commit (no `autocommit_block`).
"""
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory

from ..masking import mask_secrets

MIGRATIONS = Path(__file__).parent / "migrations"
VERSIONS = [MIGRATIONS / "versions"]  # a test adds a folder with one more version
LOCK = 7_202_601  # an advisory lock of PostgreSQL: two servers that start together change the database one by one


def alembic_config(connection: sa.Connection | None = None) -> Config:
    config = Config(attributes={"connection": connection})
    config.set_main_option("script_location", str(MIGRATIONS))
    config.set_main_option("path_separator", "os")
    config.set_main_option("version_locations", os.pathsep.join(map(str, VERSIONS)))
    return config


def migrate(engine: sa.Engine) -> None:
    """Brings the database to the current version, in one transaction: after an error it is as before."""
    with engine.begin() as connection:
        connection.execute(sa.select(sa.func.pg_advisory_xact_lock(LOCK)))
        command.upgrade(alembic_config(connection), "head")


def migrate_or_exit(engine: sa.Engine, *secrets: str) -> None:
    """The API calls this before it listens: `migrate_or_exit(engine, *settings.secrets)`. After any error it prints the
    error and ends the process with code 1."""
    try:
        migrate(engine)
    except Exception as error:
        print(f"The server does not start. The change of the database failed: {mask_secrets(str(error), *secrets)}",
              file=sys.stderr)
        sys.exit(1)


def is_current(engine: sa.Engine) -> bool:
    """Whether the database has exactly the version of this code."""
    with engine.connect() as connection:
        version = MigrationContext.configure(connection).get_current_heads()
    return set(version) == set(ScriptDirectory.from_config(alembic_config()).get_heads())


def wait_for_current_version(engine: sa.Engine, pause: Callable[[float], None] = time.sleep) -> None:
    """The worker and the scheduler call this at their start. It waits without a limit, also for a database that does
    not answer: only the API changes the structure."""
    waiting = False
    while True:
        try:
            if is_current(engine):
                return
        except sa.exc.OperationalError:
            pass
        if not waiting:
            print("Waiting until the API has changed the database to the current version", file=sys.stderr)
            waiting = True
        pause(1)
