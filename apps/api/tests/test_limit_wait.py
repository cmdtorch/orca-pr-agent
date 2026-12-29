"""The queue waits while a limit of the subscription is used up."""
from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa
from platform_api.db.models import Attempt, LimitName, LimitWeek, LogEntry, Review, ReviewState, SubscriptionLimit
from platform_api.queue import changes
from platform_api.queue import limits as queue_limits
from platform_api.queue.limits import Hold, hold_of
from platform_api.worker.records import REVIEW_TOKENS
from platform_api.worker.worker import Pace
from worker_support import (  # noqa: F401
    failure,
    limits,
    queue,
    refusal,
    report,
    reviewer,
    start_worker,
    until,
    worker_settings,
)

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
FIVE_HOUR, WEEK, OTHER = LimitName
FIVE_HOURS_END, WEEK_END = datetime(2026, 1, 10, 14, tzinfo=UTC), datetime(2026, 1, 15, 9, tzinfo=UTC)
USED_UP = "The limit of the subscription is used up"
PENDING = ("pending", "Review in progress")


@pytest.fixture
def settings(worker_settings):  # noqa: F811
    """The API uses the stub of the reviewer too."""
    return worker_settings


@pytest.fixture
def hold(session, clock):
    """`hold()`: what holds the queue now."""
    def hold():
        session.rollback()
        return hold_of(session, clock())
    return hold


@pytest.fixture
def used_up(session, clock):
    """`used_up("week", time)`: a review was refused because of this limit."""
    def used_up(name, resets_at):
        queue_limits.save_refusal(session, clock(), name, resets_at)
        session.commit()
    return used_up


@pytest.fixture
def percent(session):
    """`percent()`: {name: used percentage}."""
    def percent():
        session.rollback()
        rows = session.execute(sa.select(SubscriptionLimit.name, SubscriptionLimit.used_percent))
        return {name: used for name, used in rows}
    return percent


def done(*reviews):
    until(lambda: {review.state for review in reviews} == {DONE}, *reviews)


def refused(review, attempts=1):
    until(lambda: review.state is WAITING and len(review.attempts) == attempts, review)


def nothing_starts(worker, reviewer, *reviews):  # noqa: F811
    """Two looks of the worker for work start none of the waiting reviews, and do not even read the settings."""
    def calls():
        return len(reviewer.calls("run")), len(reviewer.calls("settings"))

    # A look that began before the limit was known can still read the settings: it is not one of the two.
    before = worker.between_ticks(calls)
    worker.tick(), worker.tick()
    assert calls() == before
    for review in reviews:
        until(lambda: True, review)
        assert review.state is WAITING


# The queue waits for the reset of a limit


# @scenario subscription-limits :: Limit is used up
def test_a_limit_is_used_up(queue, reviewer, start_worker, clock, hold):  # noqa: F811
    reviewer.settings(max_parallel=1)
    reviewer.pull(1, reports=[report(five_hour=42, week=100)])
    first, second, third = queue.waiting(1), queue.waiting(2), queue.waiting(3)
    worker = start_worker()
    done(first)
    assert (first.url, reviewer.reviews) == ("https://github.com/acme/shop/pull/1#r1", ["a"])
    assert hold() == Hold((WEEK,), WEEK_END)
    nothing_starts(worker, reviewer, second, third)
    clock.time = WEEK_END - timedelta(seconds=1)
    nothing_starts(worker, reviewer, second, third)
    assert reviewer.asked == [["acme/shop", 1]]


# @scenario subscription-limits :: Queue goes on after the reset
def test_the_queue_goes_on_after_the_reset(queue, reviewer, start_worker, clock, used_up, hold):  # noqa: F811
    reviewer.settings(max_parallel=1)
    reviewer.pull(2)
    used_up("week", WEEK_END)
    first, second = queue.waiting(2), queue.waiting(1)
    worker = start_worker()
    nothing_starts(worker, reviewer, first, second)
    reviewer.hold("asked")
    clock.time = WEEK_END
    reviewer.wait_for("asked")  # nobody did anything
    until(lambda: first.state is RUNNING, first, second)
    assert (second.state, hold()) == (WAITING, None)
    assert Pace().tick < 30  # seconds between two looks for work in the product
    reviewer.release("asked")
    done(first, second)
    assert reviewer.asked == [["acme/shop", 2], ["acme/shop", 1]]


# @scenario subscription-limits :: Both limits are used up
def test_both_limits_are_used_up(queue, reviewer, start_worker, clock, hold):  # noqa: F811
    reviewer.settings(max_parallel=1)
    reviewer.pull(1, reports=[report(five_hour=100, week=100)])
    reviewer.pull(2)
    first, second = queue.waiting(1), queue.waiting(2)
    worker = start_worker()
    done(first)
    assert hold() == Hold((FIVE_HOUR, WEEK), WEEK_END)
    clock.time = FIVE_HOURS_END
    nothing_starts(worker, reviewer, second)
    assert hold() == Hold((WEEK,), WEEK_END)
    clock.time = WEEK_END
    done(second)


# @scenario subscription-limits :: Refused below 100%
@pytest.mark.parametrize("resets_at", ["2026-01-15T09:00:00Z", None])
def test_refused_below_100(queue, reviewer, start_worker, session, percent, hold, resets_at):  # noqa: F811
    """The report of the same attempt says 98%, and the refusal counts. Without a reset time that of the report does."""
    reviewer.pull(1, reports=[report(five_hour=42, week=98)], failures=[refusal("week", resets_at)])
    review = queue.waiting()
    worker = start_worker()
    refused(review)
    assert percent() == {FIVE_HOUR: 42, WEEK: 100}
    assert session.execute(sa.select(LimitWeek.resets_at, LimitWeek.used_percent)).all() == [(WEEK_END, 100)]
    assert hold() == Hold((WEEK,), WEEK_END)
    nothing_starts(worker, reviewer, review)


# @scenario subscription-limits :: Running review at the limit
def test_a_running_review_at_the_limit(queue, reviewer, start_worker, hold):  # noqa: F811
    reviewer.settings(max_parallel=2)
    reviewer.pull(1, repository="acme/blog", reports=[report(week=100)])
    reviewer.pull(1, review={"summary": "Not stopped"})
    reviewer.hold("published")
    other = queue.waiting(1)
    worker = start_worker()
    reviewer.wait_for("published")  # the review of `acme/shop` runs
    first = queue.waiting(1, "acme/blog")
    until(lambda: hold(), first)
    worker.tick()
    until(lambda: True, other)
    assert (other.state, other.cancel_requested_at) == (RUNNING, None)
    reviewer.release("published")
    done(first, other)
    assert (other.summary, other.attempt_count) == ("Not stopped", 1)
    # GitHub has the review already, so a stopped reviewer would end the same way, by `recover`.
    runs = [call for call in reviewer.calls("run") if call["environment"]["PRBOT_REPO"] == "acme/shop"]
    assert (len(runs), reviewer.calls("recover")) == (1, [])


# @scenario subscription-limits :: Request during the wait
def test_a_request_during_the_wait(client, queue, reviewer, start_worker, clock, used_up, session):  # noqa: F811
    reviewer.settings(max_parallel=1)
    reviewer.pull(2)
    used_up("week", WEEK_END)
    first = queue.waiting(1)
    queue.pull_request(2)
    worker = start_worker()
    answer = client.post("/api/v1/reviews", json={"repository": "acme/shop", "number": 2})
    assert (answer.status_code, answer.json()["state"]) == (202, "waiting")
    second = session.get_one(Review, answer.json()["id"])
    nothing_starts(worker, reviewer, first, second)
    clock.time = WEEK_END
    done(first, second)
    assert reviewer.asked == [["acme/shop", 2], ["acme/shop", 1]]


# @scenario subscription-limits :: Restart during the wait
def test_a_restart_during_the_wait(queue, reviewer, start_worker, clock):  # noqa: F811
    reviewer.settings(max_parallel=1)
    reviewer.pull(1, reports=[report(week=100)])
    reviewer.pull(2)
    first, second = queue.waiting(1), queue.waiting(2)
    worker = start_worker()
    done(first)
    worker.stop()
    clock.time = WEEK_END - timedelta(minutes=1)
    worker = start_worker()
    nothing_starts(worker, reviewer, second)
    clock.time = WEEK_END
    done(second)


def test_a_review_that_was_sent_before_the_limit(queue, reviewer, start_worker, clock, used_up):  # noqa: F811
    """`dispatch` has set it to `running`, and the server stopped before a task took it: it goes back to its place."""
    review = queue.waiting()
    queued_at = review.queued_at
    assert queue.dispatch() == [review.id]
    used_up("week", WEEK_END)
    clock.advance(seconds=30)
    worker = start_worker()
    until(lambda: review.state is WAITING, review)
    assert (review.attempt_count, review.attempts, review.queued_at) == (0, [], queued_at)
    nothing_starts(worker, reviewer, review)
    clock.time = WEEK_END
    done(review)


def test_a_cancel_of_a_review_that_was_sent_before_the_limit(queue, used_up):  # noqa: F811
    review = queue.waiting()
    queue.dispatch()
    used_up("week", WEEK_END)
    queue.do(changes.cancel, review.id, login="anna")
    assert queue.do(changes.start_attempt, review.id) is None
    assert (review.state, review.cancelled_by) == (CANCELLED, "anna")


def test_a_newer_commit_of_a_review_that_was_sent_before_the_limit(queue, used_up):  # noqa: F811
    review = queue.waiting()
    queue.dispatch()
    used_up("week", WEEK_END)
    queue.commit(review.pull_request, "b")
    assert queue.do(changes.start_attempt, review.id) is None
    assert queue.rows(review.pull_request) == [("a", CANCELLED), ("b", WAITING)]
    assert review.cancel_reason == "A newer commit came"


# A used-up limit costs no attempt


# @scenario subscription-limits :: Refused because of a limit
# @scenario review-queue :: Limit refusal is not a failed attempt
def test_a_refusal_costs_no_attempt(client, queue, reviewer, start_worker, clock, session):  # noqa: F811
    reviewer.settings(max_parallel=1)
    reviewer.pull(1, failures=[refusal("week")])
    reviewer.pull(2)
    first = queue.waiting(1)
    clock.advance(minutes=1)
    second = queue.waiting(2)
    worker = start_worker()
    refused(first)
    assert (first.state, first.attempt_count, first.not_before) == (WAITING, 0, None)
    assert (first.queued_at, first.requested_at) == (clock() - timedelta(minutes=1), None)
    assert (first.claimed_at, first.heartbeat_at, first.finished_at) == (None, None, None)
    [entry] = [entry for entry in client.get("/api/v1/queue").json() if entry["id"] == first.id]
    assert (entry["state"], entry["attempts"]) == ("waiting", 0)
    [attempt] = client.get(f"/api/v1/reviews/{first.id}").json()["attempts"]
    assert (attempt["number"], attempt["error"]) == (1, USED_UP)
    assert attempt["finished_at"]
    text = f"Attempt 1 of the review failed: {USED_UP}"
    assert session.scalars(sa.select(LogEntry.problem).filter_by(text=text)).all() == [True]
    nothing_starts(worker, reviewer, first, second)

    clock.time = WEEK_END  # no pause of 5 minutes, and the earlier place
    done(first, second)
    assert [number for _, number in reviewer.asked] == [1, 1, 2]
    assert [call["args"] for call in reviewer.calls("run")][:2] == [["run", "1", "--attempt", "1"]] * 2
    assert [(a.number, a.error) for a in first.attempts] == [(1, USED_UP), (2, None)]
    assert (first.attempt_count, first.error) == (1, None)


# @scenario subscription-limits :: Refused at the third attempt
def test_refused_at_the_third_attempt(queue, reviewer, start_worker, clock):  # noqa: F811
    reviewer.pull(1, failures=[failure("first"), failure("second"), refusal("week"), failure("third")])
    review = queue.waiting()
    start_worker()
    for times in (1, 2):
        until(lambda: review.attempt_count == times and review.state is WAITING, review)
        clock.advance(minutes=5)
    refused(review, 3)
    assert (review.state, review.attempt_count) == (WAITING, 2)
    assert [attempt.error for attempt in review.attempts] == ["first", "second", USED_UP]
    late = ("pending", "⏳ Late: the subscription limit is used up. Goes on after 15 Jan, 09:00 UTC")
    until(lambda: reviewer.statuses() == [PENDING] * 3 + [late])  # no status `error`
    assert [call["args"][2] for call in reviewer.calls("status")] == ["pending"]

    clock.time = WEEK_END
    until(lambda: review.state is FAILED, review)  # the real third attempt
    assert (review.attempt_count, review.error, len(review.attempts)) == (3, "third", 4)
    assert [call["args"][3] for call in reviewer.calls("run")] == ["1", "2", "3", "3"]


# @scenario subscription-limits :: Cancelled at the limit
def test_cancelled_at_the_limit(queue, reviewer, start_worker, hold):  # noqa: F811
    reviewer.ignores_term()  # it refuses before it stops
    reviewer.pull(1, failures=[refusal("week")])
    reviewer.hold("asked")
    review = queue.waiting()
    start_worker(pace=Pace(tick=0.1, beat=0.1, watch=60))
    reviewer.wait_for("asked")
    queue.do(changes.cancel, review.id, login="anna")
    reviewer.release("asked")
    until(lambda: review.state is not RUNNING, review)
    assert (review.state, review.cancelled_by, review.cancel_reason) == (CANCELLED, "anna", None)
    assert hold() == Hold((WEEK,), WEEK_END)


def test_a_newer_commit_came_before_the_refusal(queue, reviewer, start_worker, hold):  # noqa: F811
    reviewer.pull(1, failures=[refusal("week")])
    reviewer.hold("asked")
    review = queue.waiting()
    start_worker()
    reviewer.wait_for("asked")
    queue.commit(review.pull_request, "b")
    reviewer.release("asked")
    until(lambda: review.state is not RUNNING, review)
    assert (review.state, review.cancel_reason) == (CANCELLED, "A newer commit came")
    assert queue.rows(review.pull_request) == [("a", CANCELLED), ("b", WAITING)]
    assert hold() == Hold((WEEK,), WEEK_END)


# The wait can end early


# @scenario subscription-limits :: Bigger subscription
def test_a_bigger_subscription(queue, reviewer, start_worker, clock, used_up, percent, hold):  # noqa: F811
    clock.time = WEEK_END - timedelta(days=3)
    used_up("week", WEEK_END)
    used_up(None, None)
    review = queue.waiting()
    worker = start_worker()
    reviewer.limits(five_hour=(3, "2026-01-12T14:00:00Z"), week=40)
    clock.advance(minutes=59)
    nothing_starts(worker, reviewer, review)
    assert reviewer.calls("limits") == []
    clock.advance(minutes=1)
    done(review)
    assert percent() == {FIVE_HOUR: 3, WEEK: 40}
    assert hold() is None
    [call] = reviewer.calls("limits")
    assert (call["args"], call["team"]) == (["limits"], {"common": {}})
    clock.advance(hours=2)
    worker.tick()
    assert len(reviewer.calls("limits")) == 1  # nothing holds the queue


# @scenario subscription-limits :: Limit is still used up
def test_the_limit_is_still_used_up(queue, reviewer, start_worker, clock, used_up, hold):  # noqa: F811
    used_up("week", WEEK_END)
    review = queue.waiting()
    worker = start_worker()
    reviewer.limits(answered=False, limit="week", resets_at="2026-01-15T09:00:00Z", week=99)
    for times in (1, 2):
        clock.advance(hours=1)
        until(lambda: len(reviewer.calls("limits")) == times)
        until(lambda: not worker.worker.asks_about_limits)
        nothing_starts(worker, reviewer, review)
        assert hold() == Hold((WEEK,), WEEK_END)
        assert len(reviewer.calls("limits")) == times  # once an hour
    assert (review.attempt_count, review.attempts, review.error) == (0, [], None)


# @scenario subscription-limits :: Unknown reset time
def test_an_unknown_reset_time(queue, reviewer, start_worker, clock, hold, percent):  # noqa: F811
    reviewer.pull(1, reports=[report(five_hour=42, week=63)], failures=[refusal(None, None)])
    review = queue.waiting()
    worker = start_worker()
    refused(review)
    assert hold() == Hold((OTHER,), None)
    assert percent() == {FIVE_HOUR: 42, WEEK: 63, OTHER: 100}
    clock.advance(hours=1)  # the question fails: nobody knows more
    until(lambda: len(reviewer.calls("limits")) == 1)
    until(lambda: not worker.worker.asks_about_limits)
    nothing_starts(worker, reviewer, review)
    reviewer.limits()  # the model answers, and reports nothing
    clock.advance(hours=1)
    done(review)
    assert (hold(), percent()) == (None, {FIVE_HOUR: 42, WEEK: 63})
    assert review.attempt_count == 1


def test_an_answer_without_a_report_ends_a_used_up_window(session, clock, used_up, percent, hold):
    used_up("week", WEEK_END)
    queue_limits.save_report(session, clock(), limits(five_hour=42))
    queue_limits.save_answer(session, clock(), {"answered": True} | limits())
    session.commit()
    assert (percent(), hold()) == ({FIVE_HOUR: 42}, None)


def test_a_slow_question_does_not_stop_the_worker(queue, reviewer, start_worker, clock, used_up):  # noqa: F811
    used_up("week", WEEK_END)
    worker = start_worker()
    reviewer.limits(week=40)
    reviewer.hold("limits")
    clock.advance(hours=1)
    reviewer.wait_for("limits")
    clock.advance(hours=1)
    worker.tick(), worker.tick()
    assert len(reviewer.calls("limits")) == 1
    reviewer.release("limits")
    done(queue.waiting())


def test_a_failed_question_is_a_problem_once(reviewer, start_worker, clock, used_up, session):  # noqa: F811
    used_up("week", WEEK_END)
    worker = start_worker()
    for times in (1, 2):
        clock.advance(hours=1)
        until(lambda: len(reviewer.calls("limits")) == times)
        until(lambda: not worker.worker.asks_about_limits)
    session.rollback()
    texts = session.scalars(sa.select(LogEntry.text).where(LogEntry.problem)).all()
    assert texts == ["The question about the used-up limit was not answered: The model did not answer"]


def test_the_first_question_after_a_restart(reviewer, start_worker, clock, used_up):  # noqa: F811
    """The hour goes on while the server is off."""
    used_up("week", WEEK_END)
    clock.advance(hours=1)
    start_worker()
    until(lambda: len(reviewer.calls("limits")) == 1)


# What holds the queue


@pytest.mark.parametrize("known", [None, FIVE_HOURS_END])
def test_a_reset_time_that_has_passed_is_unknown(clock, used_up, hold, known):
    """Else the queue would start the review again and again."""
    clock.time = FIVE_HOURS_END + timedelta(minutes=1)
    used_up("five_hour", known)
    assert hold() == Hold((FIVE_HOUR,), None)


def test_one_unknown_reset_time_makes_the_end_unknown(clock, used_up, hold):
    used_up("week", WEEK_END)
    used_up(None, None)
    assert hold() == Hold((WEEK, OTHER), None)


def test_a_late_report_does_not_end_a_refusal(session, clock, used_up, hold):
    """Another review ran at the same time. Its report brings the reset time that the refusal did not know."""
    used_up("week", None)
    queue_limits.save_report(session, clock(), limits(week=98))
    session.commit()
    assert hold() == Hold((WEEK,), WEEK_END)
    assert session.execute(sa.select(LimitWeek.resets_at, LimitWeek.used_percent)).all() == [(WEEK_END, 100)]


# The tokens of a review are saved


def tokens(session, review):
    session.rollback()
    return session.scalar(sa.select(REVIEW_TOKENS).where(Review.id == review.id))


# @scenario review-tokens :: Tokens of one attempt
def test_the_tokens_of_one_attempt(queue, reviewer, start_worker, session):  # noqa: F811
    """The reviewer adds the four numbers: `test_the_limits_after_a_review` does it with the real one."""
    reviewer.pull(1, reports=[report(tokens=12_000 + 8_000 + 150_000 + 42_000)])
    review = queue.waiting()
    start_worker()
    done(review)
    assert tokens(session, review) == 212_000


# @scenario review-tokens :: Tokens of two attempts
def test_the_tokens_of_two_attempts(queue, reviewer, start_worker, clock, session):  # noqa: F811
    reviewer.pull(1, reports=[report(tokens=100_000), report(tokens=212_000)], failures=[failure("overloaded")])
    review = queue.waiting()
    start_worker()
    until(lambda: review.attempt_count == 1 and review.state is WAITING, review)
    assert tokens(session, review) == 100_000
    clock.advance(minutes=5)
    done(review)
    assert [attempt.tokens for attempt in review.attempts] == [100_000, 212_000]
    assert tokens(session, review) == 312_000


# @scenario review-tokens :: Attempt without a report
def test_an_attempt_without_a_report(queue, reviewer, start_worker, session):  # noqa: F811
    reviewer.pull(1, failures=[failure("no memory", "crash")])
    review = queue.waiting()
    start_worker()
    until(lambda: review.attempt_count == 1 and review.state is WAITING, review)
    assert [attempt.tokens for attempt in review.attempts] == [None]
    assert tokens(session, review) is None
    session.add(Attempt(review_id=review.id, number=2, started_at=queue.clock(), tokens=0))
    session.commit()
    assert tokens(session, review) == 0  # known, and not the same
