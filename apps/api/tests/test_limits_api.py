"""`GET /limits`: the windows of the subscription, its weeks and what holds the queue."""
from datetime import UTC, datetime, timedelta

import pytest
from platform_api.db.models import LimitWeek
from platform_api.queue import limits as queue_limits
from worker_support import limits

LIMITS = "/api/v1/limits"
FIVE_HOURS_END, WEEK_END = datetime(2026, 1, 10, 14, tzinfo=UTC), datetime(2026, 1, 15, 9, tzinfo=UTC)
NOON, FIVE_HOURS_ENDS, WEEK_ENDS = "2026-01-10T12:00:00Z", "2026-01-10T14:00:00Z", "2026-01-15T09:00:00Z"
NO_DATA = {"five_hour": None, "week": None, "reported_at": None, "weeks": [], "hold": None}


def text(time):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ")


def week(used, resets_at=WEEK_END):
    return {"starts_at": text(resets_at - timedelta(days=7)), "resets_at": text(resets_at), "used_percent": used}


@pytest.fixture
def save(session, clock):
    """`save(five_hour=..., week=...)`: a report of a review, with the arguments of `worker_support.limits`."""
    def save(**windows):
        queue_limits.save_report(session, clock(), limits(**windows))
        session.commit()
    return save


@pytest.fixture
def refuse(session, clock):
    """`refuse("week", time)`: the model refuses a review because of this limit."""
    def refuse(name=None, resets_at=None):
        queue_limits.save_refusal(session, clock(), name, resets_at)
        session.commit()
    return refuse


def read(client):
    answer = client.get(LIMITS)
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_without_a_session(browser):
    answer = browser().get(LIMITS)
    assert (answer.status_code, answer.json()) == (401, {"error": {"text": "Sign in first", "field": None}})


def test_no_data(client):
    assert read(client) == NO_DATA


def test_both_windows(client, save, clock):
    save(five_hour=42, week=63)
    clock.advance(minutes=2)
    assert read(client) == {
        "five_hour": {"used_percent": 42, "resets_at": FIVE_HOURS_ENDS},
        "week": {"used_percent": 63, "resets_at": WEEK_ENDS}, "reported_at": NOON, "weeks": [week(63)], "hold": None}


def test_the_time_is_the_one_of_the_last_report(client, save, clock):
    save(week=63)
    clock.advance(minutes=2)
    save(five_hour=42)
    clock.advance(minutes=2)
    answer = read(client)
    assert (answer["reported_at"], answer["week"]["used_percent"]) == ("2026-01-10T12:02:00Z", 63)


def test_one_window_without_a_reset_time(client, save):
    save(five_hour=(42, None))
    assert read(client) == NO_DATA | {"five_hour": {"used_percent": 42, "resets_at": None}, "reported_at": NOON}


def test_a_window_whose_reset_time_has_passed(client, save, clock):
    """The last report stays: the page says that its window was reset."""
    save(five_hour=100, week=100)
    clock.time = WEEK_END
    answer = read(client)
    assert answer["five_hour"] == {"used_percent": 100, "resets_at": FIVE_HOURS_ENDS}
    assert (answer["week"], answer["weeks"], answer["hold"]) == (
        {"used_percent": 100, "resets_at": WEEK_ENDS}, [week(100)], None)


def test_all_weeks(client, session):
    """The oldest first, whatever the order in which they came. Nobody reviewed in the week 5."""
    ends = {number: WEEK_END - timedelta(days=7 * number) for number in range(21) if number != 5}
    for number in sorted(ends, key=lambda number: number % 4):
        session.add(LimitWeek(resets_at=ends[number], used_percent=number))
        session.flush()
    session.commit()
    assert read(client)["weeks"] == [week(number, ends[number]) for number in sorted(ends, reverse=True)]


# A used-up limit


def test_a_used_up_limit(client, save):
    save(five_hour=100, week=63)
    answer = read(client)
    assert (answer["five_hour"]["used_percent"], answer["hold"]) == (
        100, {"limits": ["five_hour"], "until": FIVE_HOURS_ENDS})


def test_a_limit_is_used_up_before_the_first_report(client, refuse, save, clock):
    """The 100% come from the refusal. The model has reported no percentage yet, and the queue is held."""
    refuse("week", WEEK_END)
    hold = {"limits": ["week"], "until": WEEK_ENDS}
    answer = read(client)
    assert {name: answer[name] for name in ("five_hour", "week", "reported_at", "hold")} == {
        "five_hour": None, "week": None, "reported_at": None, "hold": hold}
    clock.advance(minutes=1)
    save(week=98)  # another review ran at the same time
    answer = read(client)
    assert (answer["week"], answer["reported_at"], answer["hold"]) == (
        {"used_percent": 100, "resets_at": WEEK_ENDS}, "2026-01-10T12:01:00Z", hold)


def test_a_refusal_without_a_name_before_the_first_report(client, refuse):
    refuse()
    assert read(client) == NO_DATA | {"hold": {"limits": ["other"], "until": None}}


def test_a_refusal_after_a_report(client, save, refuse):
    save(five_hour=42, week=98)
    refuse("week", WEEK_END)
    answer = read(client)
    assert (answer["five_hour"]["used_percent"], answer["week"]["used_percent"], answer["weeks"]) == (
        42, 100, [week(100)])


def test_a_refusal_of_a_window_that_was_not_reported(client, save, refuse, clock):
    """The other one was: there is data, and the week is used up on all pages."""
    save(five_hour=42)
    clock.advance(minutes=1)
    refuse("week", WEEK_END)
    assert read(client) == {
        "five_hour": {"used_percent": 42, "resets_at": FIVE_HOURS_ENDS},
        "week": {"used_percent": 100, "resets_at": WEEK_ENDS}, "reported_at": "2026-01-10T12:01:00Z",
        "weeks": [week(100)], "hold": {"limits": ["week"], "until": WEEK_ENDS}}


def test_a_refusal_without_a_name_after_a_report(client, save, refuse, clock):
    save(five_hour=42, week=63)
    clock.advance(minutes=1)
    refuse()
    answer = read(client)
    assert (answer["five_hour"]["used_percent"], answer["week"]["used_percent"], answer["reported_at"]) == (
        42, 63, NOON)
    assert answer["hold"] == {"limits": ["other"], "until": None}
