"""How team leads manage the accounts, and how each changes the own password."""
import pytest
import sqlalchemy as sa
from platform_api.db.models import Account, LogEntry

NEW_PASSWORD = "twelve-chars"
SHORT_PASSWORD = "eleven-char"
SHORT = "A password has at least 12 characters"


@pytest.fixture
def boris(sign_in):
    """The client of a second team lead who is signed in."""
    return sign_in("boris")


def result(answer):
    return answer.status_code, answer.json()


def error(text, field=None):
    return {"error": {"text": text, "field": field}}


def signs_in(client, login, password):
    status = client.post("/api/v1/session", json={"login": login, "password": password}).status_code
    assert status in (200, 401)
    return status == 200


def is_signed_in(client):
    status = client.get("/api/v1/accounts").status_code
    assert status in (200, 401)
    return status == 200


def logins(session):
    return set(session.scalars(sa.select(Account.login)))


def log(session, clock):
    entries = session.scalars(sa.select(LogEntry).order_by(LogEntry.id)).all()
    assert all(entry.at == clock() and not entry.problem for entry in entries)
    return [(entry.login, entry.text) for entry in entries]


def test_the_passwords_of_these_tests_are_at_the_border():
    assert (len(NEW_PASSWORD), len(SHORT_PASSWORD)) == (12, 11)


# The settings API owns the scenario "Create an account": it adds that the new team lead can change settings.
def test_a_new_team_lead_can_sign_in(client, browser, session, clock):
    answer = client.post("/api/v1/accounts", json={"login": "Boris.B-2_x", "password": NEW_PASSWORD})
    assert result(answer) == (201, {"login": "Boris.B-2_x", "state": "active", "last_sign_in_at": None})
    new = browser()
    assert signs_in(new, "boris.b-2_x", NEW_PASSWORD)
    assert new.post("/api/v1/accounts", json={"login": "vera", "password": NEW_PASSWORD}).status_code == 201
    assert log(session, clock) == [("anna", "The account Boris.B-2_x was created"),
                                   ("Boris.B-2_x", "The account vera was created")]
    saved = session.scalars(sa.select(Account.password_hash).where(Account.login == "vera")).one()
    assert saved.startswith("$argon2id$")


# @scenario user-access :: Existing login
def test_a_login_exists_only_once(client, browser, session):
    answer = client.post("/api/v1/accounts", json={"login": "ANNA", "password": NEW_PASSWORD})
    assert result(answer) == (409, error("This login exists already", "login"))
    assert logins(session) == {"anna"}
    assert signs_in(browser(), "anna", "password-of-anna")


# @scenario user-access :: Wrong login
@pytest.mark.parametrize("login", ["ab", "an na", "", "a" * 33, "anna\n", "ånna", "an/na", "an\0na"])
def test_a_login_has_only_the_allowed_characters(client, session, login):
    answer = client.post("/api/v1/accounts", json={"login": login, "password": NEW_PASSWORD})
    assert result(answer) == (
        422, error("A login has 3 to 32 letters, digits, dots, hyphens or underscores", "login"))
    assert logins(session) == {"anna"}


@pytest.mark.parametrize("login", ["abc", "a" * 32])
def test_the_shortest_and_the_longest_login(client, session, login):
    assert client.post("/api/v1/accounts", json={"login": login, "password": NEW_PASSWORD}).status_code == 201
    assert logins(session) == {"anna", login}


# @scenario user-access :: Short password
def test_a_new_account_needs_a_long_password(client, session):
    answer = client.post("/api/v1/accounts", json={"login": "boris", "password": SHORT_PASSWORD})
    assert result(answer) == (422, error(SHORT, "password"))
    assert logins(session) == {"anna"}


# @scenario user-access :: Block an account
def test_a_blocked_team_lead_is_signed_out(client, boris, session, clock):
    assert is_signed_in(boris)
    answer = client.post("/api/v1/accounts/Boris/block")
    assert result(answer) == (200, {"login": "boris", "state": "blocked", "last_sign_in_at": "2026-01-10T12:00:00Z"})
    assert result(boris.get("/api/v1/accounts")) == (401, error("Sign in first"))
    assert is_signed_in(client)
    assert log(session, clock) == [("anna", "The account boris was blocked")]


# @scenario user-access :: Block the own account
@pytest.mark.parametrize("login", ["anna", "ANNA"])
def test_a_team_lead_cannot_block_the_own_account(client, session, clock, login):
    answer = client.post(f"/api/v1/accounts/{login}/block")
    assert result(answer) == (409, error("You cannot block your own account"))
    assert session.scalars(sa.select(Account)).one().blocked_at is None
    assert is_signed_in(client)
    assert log(session, clock) == []


# @scenario user-access :: New password for an account
def test_a_new_password_ends_the_sessions_of_the_account(client, boris, browser, session, clock):
    second = browser()
    assert signs_in(second, "boris", "password-of-boris")
    answer = client.put("/api/v1/accounts/boris/password", json={"new_password": NEW_PASSWORD})
    assert (answer.status_code, answer.content) == (204, b"")
    assert (is_signed_in(boris), is_signed_in(second), is_signed_in(client)) == (False, False, True)
    assert not signs_in(browser(), "boris", "password-of-boris")
    assert signs_in(browser(), "boris", NEW_PASSWORD)
    assert log(session, clock) == [("anna", "The account boris got a new password")]


# @scenario user-access :: Short password in a reset
def test_a_reset_needs_a_long_password(client, boris, browser):
    answer = client.put("/api/v1/accounts/boris/password", json={"new_password": SHORT_PASSWORD})
    assert result(answer) == (422, error(SHORT, "new_password"))
    assert is_signed_in(boris)
    assert signs_in(browser(), "boris", "password-of-boris")


# @scenario user-access :: Reset of the own password
@pytest.mark.parametrize("login", ["anna", "ANNA"])
def test_the_own_password_needs_the_present_one(client, browser, login):
    answer = client.put(f"/api/v1/accounts/{login}/password", json={"new_password": NEW_PASSWORD})
    assert result(answer) == (
        422, error("Your own password changes only with the present password", "present_password"))
    assert is_signed_in(client)
    assert signs_in(browser(), "anna", "password-of-anna")
    assert not signs_in(browser(), "anna", NEW_PASSWORD)


# @scenario user-access :: Unblock an account
def test_an_unblocked_account_works_again(client, boris, browser, session, clock):
    client.post("/api/v1/accounts/boris/block")
    assert not signs_in(browser(), "boris", "password-of-boris")
    answer = client.post("/api/v1/accounts/boris/unblock")
    assert result(answer) == (200, {"login": "boris", "state": "active", "last_sign_in_at": "2026-01-10T12:00:00Z"})
    assert not is_signed_in(boris)  # the session of before does not come back
    assert signs_in(browser(), "boris", "password-of-boris")
    assert log(session, clock)[-1] == ("anna", "The account boris was unblocked")


# @scenario user-access :: Unknown account
@pytest.mark.parametrize("login", ["nobody", "an%20na", "an%00na"])
@pytest.mark.parametrize("method, action, body", [
    ("POST", "block", None), ("POST", "unblock", None), ("PUT", "password", {"new_password": NEW_PASSWORD})])
def test_an_unknown_account_is_not_found(client, login, method, action, body):
    answer = client.request(method, f"/api/v1/accounts/{login}/{action}", json=body)
    assert result(answer) == (404, error("There is no account with this login"))


# @scenario user-access :: List of accounts
def test_the_list_of_accounts(client, add_account, session, clock):
    clock.advance(hours=1)
    add_account("Vera")
    add_account("boris").blocked_at = clock()
    session.commit()
    assert result(client.get("/api/v1/accounts")) == (200, [
        {"login": "anna", "state": "active", "last_sign_in_at": "2026-01-10T12:00:00Z"},
        {"login": "boris", "state": "blocked", "last_sign_in_at": None},
        {"login": "Vera", "state": "active", "last_sign_in_at": None}])


# The own password


# @scenario user-access :: Correct present password
def test_a_team_lead_changes_the_own_password(client, boris, browser, session, clock):
    other = browser()
    assert signs_in(other, "anna", "password-of-anna")
    answer = client.put("/api/v1/password", json={"present_password": "password-of-anna",
                                                  "new_password": NEW_PASSWORD})
    assert (answer.status_code, answer.content) == (204, b"")
    assert (is_signed_in(client), is_signed_in(other), is_signed_in(boris)) == (True, False, True)
    assert signs_in(browser(), "anna", NEW_PASSWORD)
    assert not signs_in(browser(), "anna", "password-of-anna")
    assert log(session, clock) == [("anna", "The account anna got a new password")]


# @scenario user-access :: Wrong present password
def test_a_wrong_present_password_changes_nothing(client, browser):
    answer = client.put("/api/v1/password", json={"present_password": "password-of-boris",
                                                  "new_password": NEW_PASSWORD})
    assert result(answer) == (422, error("The present password is wrong", "present_password"))
    assert signs_in(browser(), "anna", "password-of-anna")
    assert not signs_in(browser(), "anna", NEW_PASSWORD)


# @scenario user-access :: New password is too short
def test_the_own_new_password_is_long(client, browser):
    answer = client.put("/api/v1/password", json={"present_password": "password-of-anna",
                                                  "new_password": SHORT_PASSWORD})
    assert result(answer) == (422, error(SHORT, "new_password"))
    assert signs_in(browser(), "anna", "password-of-anna")
    assert not signs_in(browser(), "anna", SHORT_PASSWORD)
