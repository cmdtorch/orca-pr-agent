"""The settings of the server, read from environment variables once at the start.

Every command of the product (the API, the worker, the scheduler) calls `settings_or_exit()` first.
"""
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import sqlalchemy as sa

REQUIRED = ("GITHUB_APP_ID", "GITHUB_APP_KEY_FILE", "GITHUB_WEBHOOK_SECRET", "POSTGRES_PASSWORD",
            "CLAUDE_CODE_OAUTH_TOKEN", "PUBLIC_URL")
REVIEWER = Path(__file__).resolve().parents[3] / "auto-review" / "bridge.py"  # in a copy of the repository
WEB_FILES = Path(__file__).resolve().parents[3] / "apps" / "web" / "dist"  # in a copy of the repository, after a build


class SettingsError(Exception):
    """The server cannot start with these settings. `problems` has one text for each problem, without secret values."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Settings:
    github_app_id: str
    github_app_key_file: Path
    github_webhook_secret: str = field(repr=False)
    postgres_password: str = field(repr=False)
    model_token: str = field(repr=False)
    public_url: str  # without a slash at the end, so that it can be compared with the header `Origin`
    postgres_host: str  # a name, or the folder of a Unix socket
    postgres_user: str
    postgres_db: str
    redis_url: str
    reviewer_path: Path  # of bridge.py
    reviewer_data: Path | None  # the folder for the data of all repositories; empty: `data` next to bridge.py
    web_files: Path  # the folder of the built web interface. Without it the server has no pages

    @property
    def database_url(self) -> sa.URL:
        socket = self.postgres_host.startswith("/")
        return sa.URL.create("postgresql+psycopg", self.postgres_user, self.postgres_password,
                             host=None if socket else self.postgres_host, database=self.postgres_db,
                             query={"host": self.postgres_host} if socket else {})

    @property
    def secrets(self) -> tuple[str, ...]:
        """The secret values for `mask_secrets`. The GitHub access token is not a setting: the caller adds it."""
        return self.github_webhook_secret, self.postgres_password, self.model_token


def load_settings(environ: Mapping[str, str]) -> Settings:
    """Reads and checks the settings. Raises SettingsError with all problems."""
    missing = [name for name in REQUIRED if not environ.get(name, "").strip()]
    problems = [f"Required setting is missing: {name}" for name in missing]
    if "GITHUB_APP_KEY_FILE" not in missing:
        path = environ["GITHUB_APP_KEY_FILE"]
        try:
            with open(path, "rb"):
                pass
        except OSError as error:
            problems.append(f"GITHUB_APP_KEY_FILE cannot be read: {path}: {error.strerror}")
    if problems:
        raise SettingsError(problems)
    return Settings(
        github_app_id=environ["GITHUB_APP_ID"],
        github_app_key_file=Path(environ["GITHUB_APP_KEY_FILE"]),
        github_webhook_secret=environ["GITHUB_WEBHOOK_SECRET"],
        postgres_password=environ["POSTGRES_PASSWORD"],
        model_token=environ["CLAUDE_CODE_OAUTH_TOKEN"],
        public_url=environ["PUBLIC_URL"].rstrip("/"),
        postgres_host=environ.get("POSTGRES_HOST") or "postgres",
        postgres_user=environ.get("POSTGRES_USER") or "platform",
        postgres_db=environ.get("POSTGRES_DB") or "platform",
        redis_url=environ.get("REDIS_URL") or "redis://redis:6379/0",
        reviewer_path=Path(environ.get("REVIEWER_PATH") or REVIEWER),
        reviewer_data=Path(environ["REVIEWER_DATA"]) if environ.get("REVIEWER_DATA") else None,
        web_files=Path(environ.get("WEB_FILES") or WEB_FILES),
    )


def settings_or_exit(environ: Mapping[str, str] = os.environ) -> Settings:
    """The check at the start: gives the settings, or prints every problem and ends the process with code 1."""
    try:
        return load_settings(environ)
    except SettingsError as error:
        for problem in error.problems:
            print(f"The server does not start. {problem}", file=sys.stderr)
        sys.exit(1)
