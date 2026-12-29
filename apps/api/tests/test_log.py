"""The log of the bot, as a team lead reads it."""
from datetime import UTC, datetime, timedelta

import pytest
from platform_api.db.models import LogEntry, Repository, ReviewState
from worker_support import (  # noqa: F401
    failure,
    queue,
    reviewer,
    start_worker,
    until,
    worker_settings,
)

LOG, SHOP, OTHER = "/api/v1/log", "acme/shop", "acme/other"
NOON = "2026-01-10T12:00:00Z"


@pytest.fixture
def settings(worker_settings):  # noqa: F811
    return worker_settings


def read(client, **query):
    answer = client.get(LOG, params=query)
    assert answer.status_code == 200, answer.text
    return answer.json()


def texts(client, **query):
    """The log as (the texts, the total)."""
    answer = read(client, **query)
    return [entry["text"] for entry in answer["entries"]], answer["total"]


@pytest.fixture
def add(session, clock):
    """`add("text", ...)`: saves an entry with the columns of `LogEntry`, at the time of the clock."""
    def add(text, **values):
        session.add(LogEntry(**{"at": clock(), "text": text} | values))
        session.commit()
    return add


@pytest.fixture
def repositories(session, clock):
    found = [Repository(name=name, installed_at=clock()) for name in (SHOP, OTHER)]
    session.add_all(found)
    session.commit()
    return found


# @scenario review-records :: Only problems
def test_only_problems(client, queue, reviewer, start_worker):  # noqa: F811
    reviewer.pull(1, failures=[failure("overloaded")])
    review = queue.waiting()
    start_worker()
    until(lambda: review.error and review.state is ReviewState.WAITING, review)
    assert "#1 start" in texts(client)[0]
    assert texts(client, only_problems=True) == (
        ["Attempt 1 of the review failed: overloaded", "#1 FAILED: overloaded"], 2)
    assert all(entry["problem"] for entry in read(client, only_problems=True)["entries"])
    assert texts(client, only_problems=False) == texts(client)


# @scenario review-records :: Second page of the log
def test_the_pages_of_the_log(client, session, clock):
    session.add_all(LogEntry(at=clock() - timedelta(minutes=age), text=f"entry {age}") for age in range(130))
    session.commit()
    assert texts(client) == ([f"entry {age}" for age in range(100)], 130)
    assert texts(client, page=2) == ([f"entry {age}" for age in range(100, 130)], 130)
    for page in (3, 2 ** 80):
        assert texts(client, page=page) == ([], 130)


# @scenario review-records :: Action of a team lead
def test_an_action_of_a_team_lead(client, queue):  # noqa: F811
    review = queue.waiting(7)
    assert client.post(f"/api/v1/reviews/{review.id}/cancel").status_code == 200
    [entry] = read(client)["entries"]
    assert {**entry, "id": None} == {
        "id": None, "at": NOON, "text": "The review was cancelled", "problem": False, "login": "anna",
        "repository": SHOP, "number": 7}


def test_an_entry_without_a_repository(client, add):
    add("An event was refused", problem=True)
    [entry] = read(client)["entries"]
    assert {**entry, "id": None} == {
        "id": None, "at": NOON, "text": "An event was refused", "problem": True, "login": None, "repository": None,
        "number": None}


def test_entries_of_the_same_time_have_a_stable_order(client, add):
    for number in range(4):
        add(f"entry {number}")
    assert texts(client) == (["entry 3", "entry 2", "entry 1", "entry 0"], 4)


def test_filter_the_log(client, add, repositories, clock):
    shop, other = repositories
    for time, text, values in (
            ("2026-01-08T23:59:59.999999", "before", {"repository_id": shop.id}),
            ("2026-01-09T00:00:00", "first", {"repository_id": shop.id, "problem": True}),
            ("2026-01-09T12:00:00", "other", {"repository_id": other.id, "problem": True}),
            ("2026-01-10T12:00:00", "none", {}),
            ("2026-01-10T23:59:59.999999", "last", {"repository_id": shop.id}),
            ("2026-01-11T00:00:00", "after", {"repository_id": shop.id})):
        clock.time = datetime.fromisoformat(time).replace(tzinfo=UTC)
        add(text, **values)
    period = {"from": "2026-01-09", "to": "2026-01-10"}
    assert texts(client, **period) == (["last", "none", "other", "first"], 4)
    assert texts(client, repository=SHOP) == (["after", "last", "first", "before"], 4)
    assert texts(client, repository=SHOP, **period) == (["last", "first"], 2)
    assert texts(client, repository=SHOP, only_problems=True, **period) == (["first"], 1)
    assert read(client, repository="acme/unknown") == {"total": 0, "entries": []}


@pytest.mark.parametrize("query, field", [
    ({"page": 0}, "page"), ({"only_problems": "perhaps"}, "only_problems"), ({"from": "yesterday"}, "from"),
    ({"from": "2026-01-11", "to": "2026-01-10"}, "from"), ({"repository": "\0"}, "repository")])
def test_a_wrong_filter_of_the_log(client, query, field):
    answer = client.get(LOG, params=query)
    assert (answer.status_code, answer.json()["error"]["field"]) == (422, field)


# @scenario user-access :: Data without a session
def test_the_log_without_a_session(browser, add):
    add("An event was refused")
    answer = browser().get(LOG)
    assert (answer.status_code, answer.json()) == (401, {"error": {"text": "Sign in first", "field": None}})
