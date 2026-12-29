"""The settings of the server and the check at its start."""
from pathlib import Path

import pytest
import sqlalchemy as sa
from platform_api.settings import load_settings, settings_or_exit

REQUIRED = ["GITHUB_APP_ID", "GITHUB_APP_KEY_FILE", "GITHUB_WEBHOOK_SECRET", "POSTGRES_PASSWORD",
            "CLAUDE_CODE_OAUTH_TOKEN", "PUBLIC_URL"]


def refused_start(environment, capsys):
    """The output of a start that must end with an error."""
    with pytest.raises(SystemExit) as stop:
        settings_or_exit(environment)
    assert stop.value.code == 1
    output = capsys.readouterr()
    assert output.out == ""
    return output.err


# @scenario installation :: Missing required setting
@pytest.mark.parametrize("name", REQUIRED)
@pytest.mark.parametrize("value", [None, "", "  "])
def test_a_missing_setting_stops_the_start(required_environment, capsys, name, value):
    environment = {**required_environment, name: value}
    if value is None:
        del environment[name]
    assert refused_start(environment, capsys) == f"The server does not start. Required setting is missing: {name}\n"


def test_all_missing_settings_are_named_at_once(capsys):
    assert refused_start({}, capsys).splitlines() == [
        f"The server does not start. Required setting is missing: {name}" for name in REQUIRED]


# @scenario installation :: Key file cannot be read
def test_a_missing_key_file_stops_the_start(required_environment, tmp_path, capsys):
    path = tmp_path / "missing.pem"
    assert refused_start({**required_environment, "GITHUB_APP_KEY_FILE": str(path)}, capsys) == (
        f"The server does not start. GITHUB_APP_KEY_FILE cannot be read: {path}: No such file or directory\n")


def test_a_folder_in_place_of_the_key_file_stops_the_start(required_environment, tmp_path, capsys):
    # Docker creates a folder when the file of a mount does not exist
    assert refused_start({**required_environment, "GITHUB_APP_KEY_FILE": str(tmp_path)}, capsys) == (
        f"The server does not start. GITHUB_APP_KEY_FILE cannot be read: {tmp_path}: Is a directory\n")


def test_a_refused_start_shows_no_secret(required_environment, capsys):
    del required_environment["PUBLIC_URL"]
    error = refused_start(required_environment, capsys)
    for name in ("GITHUB_WEBHOOK_SECRET", "POSTGRES_PASSWORD", "CLAUDE_CODE_OAUTH_TOKEN"):
        assert required_environment[name] not in error


def test_the_settings_of_a_complete_environment(required_environment):
    settings = settings_or_exit({**required_environment, "PUBLIC_URL": "https://reviews.example.com/"})
    assert settings.github_app_id == "12345"
    assert settings.github_app_key_file == Path(required_environment["GITHUB_APP_KEY_FILE"])
    assert settings.github_webhook_secret == "webhook-secret-of-the-test"
    assert settings.model_token == "model-token-of-the-test"
    assert settings.public_url == "https://reviews.example.com"  # equal to the `Origin` of a browser
    assert settings.database_url == sa.URL.create(
        "postgresql+psycopg", "platform", "database-password-of-the-test", "postgres", database="platform")
    assert settings.redis_url == "redis://redis:6379/0"


def test_the_settings_do_not_print_secrets(required_environment):
    settings = load_settings(required_environment)
    text = repr(settings) + str(settings)
    assert "12345" in text
    for secret in settings.secrets:
        assert secret not in text


def test_the_settings_reach_the_servers_of_the_test_run(settings):
    engine = sa.create_engine(settings.database_url)
    with engine.connect() as connection:
        assert connection.scalar(sa.text("SELECT 1")) == 1
    engine.dispose()
