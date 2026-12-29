"""Secrets are replaced before an error or a log entry is saved."""
import pytest
from platform_api.masking import mask_secrets
from platform_api.settings import load_settings


@pytest.fixture
def secrets(required_environment):
    return load_settings(required_environment).secrets


# @scenario review-records :: Token in an error
def test_the_current_github_token_is_masked_in_an_error(secrets):
    first, current = "first-token-of-the-app", "current-token-of-the-app"  # the token changes every hour
    error = f"fatal: unable to access 'https://x-access-token:{current}@github.com/acme/shop/': 403 ({current})"
    assert mask_secrets(error, *secrets, first) == error
    assert mask_secrets(error, *secrets, current) == (
        "fatal: unable to access 'https://x-access-token:***@github.com/acme/shop/': 403 (***)")


@pytest.mark.parametrize("name", ["GITHUB_WEBHOOK_SECRET", "POSTGRES_PASSWORD", "CLAUDE_CODE_OAUTH_TOKEN"])
def test_a_secret_of_the_settings_is_masked(required_environment, secrets, name):
    assert mask_secrets(f"refused: {required_environment[name]}.", *secrets) == "refused: ***."


@pytest.mark.parametrize("token", [
    "ghs_" + "aB3" * 12,
    "ghs_12345_eyJhbGciOi.eyJpc3Mi-OiIx.c2ln_bmF0-dXJl",
    "ghp_" + "aB3" * 12,
    "github_pat_11ABCDEFG0_" + "aB3" * 12,
    "sk-ant-oat01-" + "aB3-_" * 12 + "AA",
])
def test_a_token_that_the_caller_does_not_know_is_masked(token):
    assert mask_secrets(f"refused: {token}.") == "refused: ***."


def test_a_password_in_an_address_is_masked():
    assert mask_secrets("postgresql://bot:p%40ss%2Fword@db/x and p@ss/word", "p@ss/word") == (
        "postgresql://bot:***@db/x and ***")


def test_a_secret_inside_a_longer_one_leaves_no_rest():
    assert mask_secrets("the value is secret-long", "secret", "secret-long") == "the value is ***"


def test_text_without_a_secret_stays_the_same(secrets):
    assert mask_secrets("HTTP 502 from GitHub", *secrets, None, "") == "HTTP 502 from GitHub"
