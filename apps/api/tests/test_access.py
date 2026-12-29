"""The sign-in, the sessions, and the protection of every route."""
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
import sqlalchemy as sa
from fastapi import APIRouter
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient
from github_events import GitHub
from platform_api.access import accounts
from platform_api.db.models import SignInFailure, SignInSession

WRONG = {"error": {"text": "Wrong login or password", "field": None}}
TOO_MANY = {"error": {"text": "Too many attempts. Try again later", "field": None}}
NO_SESSION = {"error": {"text": "Sign in first", "field": None}}
OTHER_SITE = {"error": {"text": "The request came from another site", "field": None}}

# The whole list: everything else needs a sign-in.
OPEN_ROUTES = {("POST", "/api/v1/session"), ("POST", "/webhooks/github"), ("GET", "/health")}


def try_sign_in(client, login, password=None):
    return client.post("/api/v1/session", json={"login": login, "password": password or f"password-of-{login}"})


def result(answer):
    return answer.status_code, answer.json()


# Sign-in


# @scenario user-access :: Correct password
def test_a_correct_password_starts_a_session(browser, add_account, session, clock):
    account = add_account("anna")
    client = browser()
    answer = try_sign_in(client, "anna")
    assert result(answer) == (200, {"login": "anna"})
    for _ in range(2):
        assert client.get("/api/v1/accounts").status_code == 200
    session.refresh(account)
    assert account.last_sign_in_at == clock()


def test_the_cookie_is_safe_and_the_database_does_not_hold_the_token(browser, add_account, session):
    add_account("anna")
    answer = try_sign_in(browser(), "anna")
    name_and_value, *attributes = answer.headers["set-cookie"].split("; ")
    token = name_and_value.removeprefix("session=")
    # The server ends the session. The cookie must live longer than 7 days, because a used session has no end.
    assert {a.lower() for a in attributes} == {"httponly", "secure", "samesite=lax", "path=/", "max-age=34560000"}
    assert len(token) >= 43
    saved = session.scalars(sa.select(SignInSession)).one()
    assert re.fullmatch("[0-9a-f]{64}", saved.token_hash) and saved.token_hash != token


# @scenario user-access :: Letter case of the login
def test_the_letter_case_of_the_login_does_not_count(browser, add_account):
    add_account("anna")
    assert result(try_sign_in(browser(), "Anna", "password-of-anna")) == (200, {"login": "anna"})


# @scenario user-access :: Wrong password
def test_a_wrong_password_is_refused(browser, add_account):
    add_account("anna")
    client = browser()
    answer = try_sign_in(client, "anna", "password-of-boris")
    assert result(answer) == (401, WRONG)
    assert "set-cookie" not in answer.headers
    assert client.get("/api/v1/accounts").status_code == 401


# @scenario user-access :: Unknown login
@pytest.mark.parametrize("login", ["boris", "", "an na", "an\0na", "ånna", "a" * 5000])
def test_an_unknown_login_gets_the_same_answer(browser, add_account, login):
    add_account("anna")
    assert result(try_sign_in(browser(), login, "password-of-anna")) == (401, WRONG)


def test_an_unknown_login_costs_the_same_check_of_a_password(browser, add_account, monkeypatch):
    add_account("anna")
    checks = []
    real = accounts.password_matches
    monkeypatch.setattr(accounts, "password_matches", lambda *args: checks.append(args[0]) or real(*args))
    for login in ("anna", "boris", "an na"):
        assert result(try_sign_in(browser(), login, "wrong-password")) == (401, WRONG)
    parameters = [saved_hash.rsplit("$", 2)[0] for saved_hash in checks]
    assert len(parameters) == 3 and len(set(parameters)) == 1  # the same cost of Argon2id each time


# @scenario user-access :: Blocked account
def test_a_blocked_account_cannot_sign_in(browser, add_account, session, clock):
    add_account("anna").blocked_at = clock()
    session.commit()
    assert result(try_sign_in(browser(), "anna")) == (401, WRONG)
    assert session.scalars(sa.select(SignInSession)).all() == []


# The limit of wrong passwords


# @scenario user-access :: Eleventh try
def test_the_eleventh_try_is_refused(browser, add_account):
    add_account("anna")
    add_account("boris")
    client = browser()
    for _ in range(10):
        assert result(try_sign_in(client, "anna", "wrong-password")) == (401, WRONG)
    assert result(try_sign_in(client, "anna")) == (429, TOO_MANY)
    assert result(try_sign_in(client, "ANNA", "password-of-anna")) == (429, TOO_MANY)
    assert try_sign_in(client, "boris").status_code == 200  # only this login is stopped


# @scenario user-access :: After the pause
def test_the_sign_in_works_again_after_the_pause(browser, add_account, clock):
    add_account("anna")
    client = browser()
    for _ in range(9):
        try_sign_in(client, "anna", "wrong-password")
    clock.advance(minutes=14)
    assert result(try_sign_in(client, "anna", "wrong-password")) == (401, WRONG)  # the tenth
    clock.advance(minutes=14, seconds=59)  # the first nine are older than 15 minutes, the tenth is not
    assert result(try_sign_in(client, "anna")) == (429, TOO_MANY)
    clock.advance(seconds=1)
    assert result(try_sign_in(client, "anna")) == (200, {"login": "anna"})


def test_a_refused_try_does_not_make_the_pause_longer(browser, add_account, clock):
    add_account("anna")
    client = browser()
    for _ in range(10):
        try_sign_in(client, "anna", "wrong-password")
    clock.advance(minutes=10)
    assert result(try_sign_in(client, "anna", "wrong-password")) == (429, TOO_MANY)
    clock.advance(minutes=5)
    assert result(try_sign_in(client, "anna", "wrong-password")) == (401, WRONG)
    assert try_sign_in(client, "anna").status_code == 200


def test_ten_wrong_passwords_over_a_longer_time_stop_nothing(browser, add_account, clock):
    add_account("anna")
    client = browser()
    for _ in range(12):
        assert result(try_sign_in(client, "anna", "wrong-password")) == (401, WRONG)
        clock.advance(minutes=1, seconds=40)  # ten of them take 15 minutes
    assert try_sign_in(client, "anna").status_code == 200


# @scenario user-access :: Login that does not exist
def test_the_limit_also_holds_for_an_unknown_login(browser):
    client = browser()
    for _ in range(10):
        assert result(try_sign_in(client, "nobody")) == (401, WRONG)
    assert result(try_sign_in(client, "nobody")) == (429, TOO_MANY)


def test_the_limit_shows_nothing_about_a_blocked_account(browser, add_account, session, clock):
    """Without this, the missing 429 would say that the password is correct."""
    add_account("anna").blocked_at = clock()
    session.commit()
    client = browser()
    assert [try_sign_in(client, "anna").status_code for _ in range(11)] == [401] * 10 + [429]


def test_the_limit_holds_for_parallel_requests(browser, add_account, session):
    add_account("anna")
    with ThreadPoolExecutor(14) as pool:
        answers = list(pool.map(lambda _: try_sign_in(browser(), "anna", "wrong-password").status_code, range(14)))
    assert sorted(answers) == [401] * 10 + [429] * 4
    assert session.scalar(sa.select(sa.func.count(SignInFailure.id))) == 10


def test_old_wrong_passwords_and_old_sessions_are_removed(browser, client, session, clock):
    try_sign_in(browser(), "nobody")
    clock.advance(days=8)
    try_sign_in(browser(), "anna", "wrong-password")
    try_sign_in(browser(), "anna")
    assert [failure.login for failure in session.scalars(sa.select(SignInFailure))] == ["anna"]
    assert [row.created_at for row in session.scalars(sa.select(SignInSession))] == [clock()]


# The end of a session


# @scenario user-access :: Sign-out
def test_a_session_ends_with_the_sign_out(client, browser):
    other = browser()
    try_sign_in(other, "anna")
    token = client.cookies["session"]
    answer = client.delete("/api/v1/session")
    assert (answer.status_code, answer.content) == (204, b"")
    assert "session" not in client.cookies  # the browser forgets it
    client.cookies.set("session", token)  # and the server refuses it
    assert result(client.get("/api/v1/accounts")) == (401, NO_SESSION)
    assert other.get("/api/v1/accounts").status_code == 200  # a session of another browser goes on


# @scenario user-access :: Unused session
def test_an_unused_session_ends_after_seven_days(client, clock):
    clock.advance(days=3)
    assert client.get("/api/v1/accounts").status_code == 200
    clock.advance(days=7, minutes=1)
    assert result(client.get("/api/v1/accounts")) == (401, NO_SESSION)


# @scenario user-access :: Used session
def test_a_used_session_goes_on(client, session, clock):
    start = clock()
    clock.advance(days=5)
    assert client.get("/api/v1/accounts").status_code == 200
    clock.advance(days=4)
    assert client.get("/api/v1/accounts").status_code == 200
    clock.advance(days=1)
    row = session.scalars(sa.select(SignInSession)).one()
    assert (clock() - row.created_at, clock() - row.last_used_at) == (timedelta(days=10), timedelta(days=1))
    assert row.created_at == start
    assert client.get("/api/v1/accounts").status_code == 200


# Every route


def every_route(app):
    """Every method and path that the server has, also of the groups that come later. A parameter gets the value 1."""
    routes = []
    for route in iter_route_contexts(app.routes):
        assert route.methods, f"The test cannot try {route.path}: it is not a usual route"
        routes += [(method, re.sub(r"\{[^}]*\}", "1", route.path)) for method in sorted(route.methods)]
    return routes


@pytest.fixture
def later_router(app):
    """A router that a later group adds with one line, and that says nothing about the sign-in."""
    router = APIRouter(prefix="/api/v1/later")
    calls = []
    router.add_api_route("/{number}", lambda number: calls.append(number), methods=["GET", "POST", "PATCH"])
    app.include_router(router)
    return calls


def test_every_route_needs_a_sign_in(app, browser, later_router):
    routes = every_route(app)
    assert {("GET", "/api/v1/accounts"), ("GET", "/api/v1/openapi.json"), ("PATCH", "/api/v1/later/1")} <= set(routes)
    client = browser()
    for method, path in routes:
        if (method, path) in OPEN_ROUTES or (method, path) == ("HEAD", "/health"):
            continue
        answer = client.request(method, path)
        assert answer.status_code == 401, (method, path)
        if method != "HEAD":
            assert answer.json() == NO_SESSION, (method, path)
    assert later_router == []


@pytest.mark.parametrize("token", ["", "wrong", "å" * 3])
def test_a_wrong_token_is_no_session(browser, client, token):
    answer = browser().get("/api/v1/accounts", headers={"Cookie": f"session={token}".encode()})
    assert result(answer) == (401, NO_SESSION)


def test_without_a_session_the_server_does_not_say_which_paths_exist(browser):
    client = browser()
    assert result(client.get("/api/v1/missing")) == (401, NO_SESSION)
    assert result(client.post("/api/v1/accounts", content=b"{no json")) == (401, NO_SESSION)


def test_only_the_open_method_of_a_path_is_open(browser):
    assert result(browser().delete("/api/v1/session")) == (401, NO_SESSION)


def test_the_description_of_the_api_is_given_to_a_team_lead(client):
    answer = client.get("/api/v1/openapi.json")
    assert answer.status_code == 200
    assert "/api/v1/accounts" in answer.json()["paths"]
    assert client.get("/docs").status_code == 404


# Requests of another site


@pytest.mark.parametrize("origin", ["https://evil.example.com", "http://reviews.example.com", "null",
                                    "https://reviews.example.com.evil.com", None])
def test_every_change_from_another_site_is_refused(app, client, later_router, origin):
    client.headers.pop("Origin")
    headers = {"Origin": origin} if origin else {}
    changes = [(method, path) for method, path in every_route(app)
               if method not in ("GET", "HEAD", "OPTIONS") and path != "/webhooks/github"]
    assert {("POST", "/api/v1/session"), ("DELETE", "/api/v1/session"), ("POST", "/api/v1/accounts/1/block"),
            ("PATCH", "/api/v1/later/1")} <= set(changes)
    for method, path in changes:
        assert result(client.request(method, path, headers=headers)) == (403, OTHER_SITE), (method, path)
    assert later_router == []
    assert client.get("/api/v1/accounts", headers=headers).status_code == 200  # reading is allowed


def test_the_block_from_another_site_changes_nothing(client, add_account, session):
    boris = add_account("boris")
    answer = client.post("/api/v1/accounts/boris/block", headers={"Origin": "https://evil.example.com"})
    assert result(answer) == (403, OTHER_SITE)
    session.refresh(boris)
    assert boris.blocked_at is None


def test_the_events_of_github_need_neither_a_session_nor_an_origin(app, settings):
    client = TestClient(app, base_url=settings.public_url)
    answer = GitHub(client, settings.github_webhook_secret).post("ping", b"{}")
    assert answer.status_code == 202
    assert not {"origin", "cookie"} & set(answer.request.headers)


# The form of errors


@pytest.mark.parametrize("method, path, body, status, text, field", [
    ("GET", "/api/v1/missing", None, 404, "Not Found", None),
    ("PATCH", "/api/v1/accounts", None, 405, "Method Not Allowed", None),
    ("POST", "/api/v1/accounts", b'{"login": "boris"}', 422, "Field required", "password"),
    ("POST", "/api/v1/accounts", b'{"login": 5, "password": "x"}', 422, "Input should be a valid string", "login"),
    ("POST", "/api/v1/accounts", b"{no json", 422, "JSON decode error", None),
    ("POST", "/api/v1/accounts", None, 422, "Field required", None),
])
def test_errors_of_the_framework_have_the_same_form(client, method, path, body, status, text, field):
    answer = client.request(method, path, content=body, headers={"Content-Type": "application/json"})
    assert result(answer) == (status, {"error": {"text": text, "field": field}})


def test_an_unexpected_error_shows_nothing(app, client, settings):
    @app.get("/api/v1/broken")
    def broken():
        raise RuntimeError("a private text")
    careful = TestClient(app, base_url=settings.public_url, cookies=client.cookies, raise_server_exceptions=False)
    assert result(careful.get("/api/v1/broken")) == (500, {"error": {"text": "The server failed", "field": None}})


def test_a_text_that_is_no_unicode_is_refused(client):
    body = b'{"login": "anna", "password": "\\ud800-twelve-chars"}'
    for path in ("/api/v1/session", "/api/v1/accounts"):
        answer = client.post(path, content=body, headers={"Content-Type": "application/json"})
        assert result(answer) == (
            422, {"error": {"text": "The password holds a broken character", "field": "password"}})


def test_a_password_in_a_wrong_request_does_not_come_back(client):
    answer = client.post("/api/v1/accounts", json={"login": ["boris"], "password": "secret-password"})
    assert answer.status_code == 422
    assert "secret-password" not in answer.text
