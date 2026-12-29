"""The state of the bot for the frame of every page: who is signed in, the worker, the queue and what holds it."""
from datetime import UTC, datetime, timedelta

import pytest
from platform_api.db.models import CommonSetting, WorkerHeartbeat
from platform_api.queue import limits as queue_limits
from platform_api.queue.changes import cancel
from worker_support import queue, reviewer, start_worker, until, worker_settings  # noqa: F401

SESSION, STATUS = "/api/v1/session", "/api/v1/status"
NOON = "2026-01-10T12:00:00Z"
FIVE_HOURS_END, WEEK_END = datetime(2026, 1, 10, 14, tzinfo=UTC), datetime(2026, 1, 15, 9, tzinfo=UTC)
NO_SESSION = {"error": {"text": "Sign in first", "field": None}}


@pytest.fixture
def settings(worker_settings):  # noqa: F811
    """The API uses the stub of the reviewer too."""
    return worker_settings


@pytest.fixture
def heartbeat(session, clock):
    """`heartbeat(max_parallel=2)`: the worker gives a sign of life now."""
    def heartbeat(**values):
        session.merge(WorkerHeartbeat(id=1, at=clock(), **values))
        session.commit()
    return heartbeat


@pytest.fixture
def used_up(session, clock):
    """`used_up("week", time)`: the model refuses a review because of this limit."""
    def used_up(name, resets_at):
        queue_limits.save_refusal(session, clock(), name, resets_at)
        session.commit()
    return used_up


def read(client, path=STATUS):
    answer = client.get(path)
    assert answer.status_code == 200, answer.text
    return answer.json()


# Who is signed in


def test_the_login_of_the_session(client, sign_in):
    assert read(client, SESSION) == {"login": "anna"}
    assert read(sign_in("Boris"), SESSION) == {"login": "Boris"}  # as it was created


@pytest.mark.parametrize("path", [SESSION, STATUS])
def test_without_a_session(browser, path):
    answer = browser().get(path)
    assert (answer.status_code, answer.json()) == (401, NO_SESSION)


# The worker


def test_the_worker_is_online_and_goes_offline_after_two_minutes(client, heartbeat, clock):
    heartbeat(max_parallel=3)
    clock.advance(seconds=6)
    assert read(client) == {
        "now": "2026-01-10T12:00:06Z", "worker": {"state": "online", "last_sign_of_life": NOON}, "max_parallel": 3,
        "running": 0, "waiting": 0, "hold": None}
    clock.advance(seconds=113, microseconds=999_999)
    assert read(client)["worker"] == {"state": "online", "last_sign_of_life": NOON}
    clock.advance(microseconds=1)
    answer = read(client)
    assert (answer["now"], answer["worker"]) == (
        "2026-01-10T12:02:00Z", {"state": "offline", "last_sign_of_life": NOON})
    assert answer["max_parallel"] == 3


def test_the_worker_has_never_started(client):
    assert read(client) == {
        "now": NOON, "worker": {"state": "offline", "last_sign_of_life": None}, "max_parallel": None,
        "running": 0, "waiting": 0, "hold": None}


# The queue


def test_the_numbers_of_the_queue(client, queue, reviewer):  # noqa: F811
    queue.running(1)
    queue.running(1, "acme/blog")
    queue.finish(queue.running(1, "acme/done"))
    queue.fail(queue.running(1, "acme/failed"), times=3)
    waiting = [queue.waiting(number, quiet=30) for number in range(2, 7)]  # the ones in a pause wait too
    queue.do(cancel, waiting[0].id, login="anna")
    answer = read(client)
    assert (answer["running"], answer["waiting"]) == (2, 4)
    assert reviewer.calls("settings") == []  # it is asked every 30 seconds, and never starts the reviewer


def test_the_hold_ends_at_the_latest_of_two_reset_times(client, used_up, clock):
    used_up("week", WEEK_END)
    used_up("five_hour", FIVE_HOURS_END)
    assert read(client)["hold"] == {"limits": ["five_hour", "week"], "until": "2026-01-15T09:00:00Z"}
    clock.time = FIVE_HOURS_END
    assert read(client)["hold"] == {"limits": ["week"], "until": "2026-01-15T09:00:00Z"}
    clock.time = WEEK_END - timedelta(seconds=1)
    assert read(client)["hold"] == {"limits": ["week"], "until": "2026-01-15T09:00:00Z"}
    clock.time = WEEK_END
    assert read(client)["hold"] is None


def test_a_hold_without_a_name_and_a_time(client, used_up):
    used_up(None, None)
    assert read(client)["hold"] == {"limits": ["other"], "until": None}


# The places of the worker


def places(client, number):
    until(lambda: read(client)["max_parallel"] == number)


def test_the_worker_says_how_many_places_it_uses(client, queue, reviewer, start_worker, session):  # noqa: F811
    """Also while no review waits: a change of a team lead shows at once."""
    reviewer.settings(max_parallel=3)
    worker = start_worker()
    places(client, 3)
    worker.tick(), worker.tick()
    assert len(reviewer.calls("settings")) == 1  # nothing changed, so the settings are not read again
    session.add(CommonSetting(key="max_parallel", value=5))
    session.commit()
    places(client, 5)
    session.delete(session.get_one(CommonSetting, "max_parallel"))
    session.commit()
    places(client, 3)


def test_more_places_than_the_worker_has(client, reviewer, start_worker):  # noqa: F811
    reviewer.settings(max_parallel=50)
    start_worker()
    places(client, 10)


def test_the_places_after_a_restart_during_a_hold(client, heartbeat, used_up, reviewer, start_worker,  # noqa: F811
                                                  clock):
    """The settings are not read then, and the last known number stays."""
    heartbeat(max_parallel=4)
    used_up("week", WEEK_END)
    clock.advance(minutes=5)
    worker = start_worker()
    worker.tick()
    until(lambda: read(client)["worker"]["state"] == "online")
    assert (read(client)["max_parallel"], reviewer.calls("settings")) == (4, [])


def test_the_places_while_the_settings_cannot_be_read(client, heartbeat, reviewer, start_worker):  # noqa: F811
    """The worker starts one review at a time then."""
    heartbeat(max_parallel=4)
    reviewer.breaks("settings")
    worker = start_worker()
    places(client, 1)
    worker.tick(), worker.tick()
    assert len(reviewer.calls("settings")) == 1


# The description of the API, from which the types of the interface are made


@pytest.mark.parametrize("path", [SESSION, STATUS, "/api/v1/limits", "/api/v1/choices", "/api/v1/statistics",
                                  "/api/v1/reviews", "/api/v1/reviews/{review_id}"])
def test_the_answers_have_exact_types(app, path):
    """Every field is always there and has a type."""
    description = app.openapi()
    schemas = description["components"]["schemas"]
    seen = set()

    def check(schema, where):
        if "$ref" in schema:
            name = schema["$ref"].rsplit("/", 1)[-1]
            if name not in seen:
                seen.add(name)
                check(schemas[name], name)
        elif "anyOf" in schema:
            for choice in schema["anyOf"]:
                check(choice, where)
        elif schema["type"] == "object":
            assert set(schema["required"]) == set(schema["properties"]), where
            for name, value in schema["properties"].items():
                check(value, f"{where}.{name}")
        elif schema["type"] == "array":
            check(schema["items"], where)

    check(description["paths"][path]["get"]["responses"]["200"]["content"]["application/json"]["schema"], path)
    assert seen
