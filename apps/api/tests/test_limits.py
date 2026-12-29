"""The limits of the subscription: what the worker saves when the model reports them."""
import sys
from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa
from platform_api.db.models import LimitName, LimitWeek, ReviewState, SubscriptionLimit
from platform_api.queue import limits as queue_limits
from platform_api.worker.records import REVIEW_TOKENS
from real_reviewer import answer, real_reviewer, real_settings  # noqa: F401
from test_queue import together
from tests.support import model_usage, rate_limits, stream
from worker_support import failure, limits, queue, report, reviewer, start_worker, until, worker_settings  # noqa: F401

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
FIVE_HOUR, WEEK, OTHER = LimitName
FIVE_HOURS_END, WEEK_END = datetime(2026, 1, 10, 14, tzinfo=UTC), datetime(2026, 1, 15, 9, tzinfo=UTC)
NEXT_WEEK_END = WEEK_END + timedelta(days=7)


@pytest.fixture
def saved(session):
    """`saved()`: the limits as {name: (percentage, reset time, time of the report)}."""
    def saved():
        session.rollback()
        return {row.name: (row.used_percent, row.resets_at, row.reported_at) for row in session.scalars(
            sa.select(SubscriptionLimit).execution_options(populate_existing=True))}
    return saved


@pytest.fixture
def weeks(session):
    """`weeks()`: the history as [(reset time, percentage)], the oldest first."""
    def weeks():
        session.rollback()
        return [tuple(row) for row in session.execute(
            sa.select(LimitWeek.resets_at, LimitWeek.used_percent).order_by(LimitWeek.resets_at))]
    return weeks


@pytest.fixture
def save(session, clock):
    """`save(five_hour=..., week=...)`: a report of a review, with the arguments of `worker_support.limits`."""
    def save(**windows):
        queue_limits.save_report(session, clock(), limits(**windows))
        session.commit()
    return save


def done(review):
    until(lambda: review.state is DONE, review)


def at(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


# The limits are read from the reviews


# @scenario subscription-limits :: Limits after a review
# @scenario review-tokens :: Tokens of one attempt
def test_the_limits_after_a_review(queue, real_reviewer, real_settings, start_worker, clock, saved,  # noqa: F811
                                   session):
    """With the real reviewer, so the numbers are those of the model: it says 42.9% and 63%."""
    output = stream({"structured_output": answer(), "modelUsage": model_usage(12_000, 8_000, 150_000, 42_000)},
                    rate_limits(0.429, 0.63))
    claude = real_reviewer.folder / "bin" / "claude"
    claude.write_text(f"#!{sys.executable}\nimport sys\nsys.stdin.read()\nprint({output!r})\n")
    head = real_reviewer.pr.head
    review = queue.commit(queue.pull_request(head=head), head)
    clock.advance(minutes=3)
    start_worker(real_settings)
    done(review)
    assert saved() == {FIVE_HOUR: (42, FIVE_HOURS_END, clock()), WEEK: (63, WEEK_END, clock())}
    assert session.scalar(sa.select(REVIEW_TOKENS)) == 212_000


# @scenario subscription-limits :: Review that fails later
def test_the_limits_of_a_review_that_fails_later(queue, reviewer, start_worker, clock, saved):  # noqa: F811
    reviewer.pull(1, reports=[report(five_hour=42, week=63)], failures=[failure("overloaded")])
    review = queue.waiting()
    start_worker()
    until(lambda: review.attempt_count == 1 and review.state is WAITING, review)
    assert review.error == "overloaded"
    assert saved() == {FIVE_HOUR: (42, FIVE_HOURS_END, clock()), WEEK: (63, WEEK_END, clock())}


# @scenario subscription-limits :: Run without limits
def test_a_run_without_limits(queue, reviewer, start_worker, clock, saved, weeks):  # noqa: F811
    reviewer.pull(1, reports=[report(five_hour=42, week=63)])
    reviewer.pull(2)
    first = queue.waiting()
    start_worker()
    done(first)
    before = saved()
    assert before == {FIVE_HOUR: (42, FIVE_HOURS_END, clock()), WEEK: (63, WEEK_END, clock())}

    clock.advance(minutes=10)
    second = queue.waiting(2)
    done(second)
    assert (saved(), weeks()) == (before, [(WEEK_END, 63)])
    assert (second.ready, second.url, second.error) == (True, "https://github.com/acme/shop/pull/2#r2", None)


def test_a_report_of_one_window(save, clock, saved, weeks):
    save(five_hour=42, week=63)
    reported = clock()
    clock.advance(minutes=1)
    save(five_hour=50)
    assert saved() == {FIVE_HOUR: (50, FIVE_HOURS_END, clock()), WEEK: (63, WEEK_END, reported)}
    assert weeks() == [(WEEK_END, 63)]


def test_a_lower_report_of_the_same_window_comes_late(save, clock, saved):
    """Two reviews run at once, and the earlier report is read last. Its reset time differs by seconds."""
    save(five_hour=50, week=(63, at(WEEK_END + timedelta(seconds=40))))
    clock.advance(seconds=5)
    save(five_hour=(48, at(FIVE_HOURS_END - timedelta(seconds=3))), week=62)
    assert saved() == {FIVE_HOUR: (50, FIVE_HOURS_END, clock()),
                       WEEK: (63, WEEK_END + timedelta(seconds=40), clock())}


def test_two_first_reports_at_the_same_time(engine, clock, saved, weeks):
    reports = [lambda s, used=used: queue_limits.save_report(s, clock(), limits(week=used)) for used in (63, 62)]
    assert together(engine, *reports) == (None, None)
    assert (saved(), weeks()) == ({WEEK: (63, WEEK_END, clock())}, [(WEEK_END, 63)])


def test_a_report_of_an_ended_window_comes_late(save, clock, saved, weeks):
    save(week=77)
    clock.time = WEEK_END + timedelta(minutes=1)
    save(week=(5, at(NEXT_WEEK_END)))
    reported = clock()
    clock.advance(minutes=1)
    save(week=78)
    assert saved() == {WEEK: (5, NEXT_WEEK_END, reported)}
    assert weeks() == [(WEEK_END, 78), (NEXT_WEEK_END, 5)]


def test_a_new_window_begins_lower(save, clock, saved):
    save(five_hour=100)
    clock.time = FIVE_HOURS_END + timedelta(minutes=1)
    end = FIVE_HOURS_END + timedelta(hours=5)
    save(five_hour=(1, at(end)))
    assert saved() == {FIVE_HOUR: (1, end, clock())}


def test_a_window_without_a_reset_time(save, clock, saved, weeks):
    """The time of the known window stays. Without a known time there is nothing to compare."""
    save(five_hour=42, week=(30, None))
    assert weeks() == []
    save(five_hour=(43, None), week=(20, None))
    assert saved() == {FIVE_HOUR: (43, FIVE_HOURS_END, clock()), WEEK: (20, None, clock())}
    clock.time = FIVE_HOURS_END
    save(five_hour=(3, None))
    assert saved()[FIVE_HOUR] == (3, None, clock())


def test_a_percentage_is_from_0_to_100(save, saved):
    save(five_hour=-1, week=104)
    assert [used for used, _, _ in saved().values()] == [0, 100]


@pytest.fixture
def reported(session):
    """`reported()`: {name: whether the model has ever reported a percentage}."""
    def reported():
        session.rollback()
        return {name: known for name, known in session.execute(
            sa.select(SubscriptionLimit.name, SubscriptionLimit.reported))}
    return reported


def test_a_refusal_is_no_report(session, save, clock, reported):
    for name in ("week", None):
        queue_limits.save_refusal(session, clock(), name, None)
    session.commit()
    save(five_hour=42)
    assert reported() == {FIVE_HOUR: True, WEEK: False, OTHER: False}
    queue_limits.save_refusal(session, clock(), "five_hour", None)  # it stays reported
    session.commit()
    save(week=98)  # the first report comes after the refusal
    assert reported() == {FIVE_HOUR: True, WEEK: True, OTHER: False}


def test_the_hourly_question_can_bring_the_first_report(session, clock, reported):
    refused = {"answered": False, "limit": "week", "resets_at": None}
    queue_limits.save_answer(session, clock(), refused | limits())
    session.commit()
    assert reported() == {WEEK: False}
    queue_limits.save_answer(session, clock(), refused | limits(five_hour=42, week=99))
    session.commit()
    assert reported() == {FIVE_HOUR: True, WEEK: True}


# The used share of every week is kept


# @scenario subscription-limits :: Two reports in one week
def test_two_reports_in_one_week(queue, reviewer, start_worker, weeks):  # noqa: F811
    first, second = queue.waiting(1), queue.waiting(2)
    reviewer.settings(max_parallel=1)
    reviewer.pull(1, reports=[report(week=40)])
    reviewer.pull(2, reports=[report(week=(63, at(WEEK_END + timedelta(seconds=2))))])  # the same time, as it comes
    start_worker()
    done(first), done(second)
    assert weeks() == [(WEEK_END, 63)]


# @scenario subscription-limits :: New week
def test_a_new_week(queue, reviewer, start_worker, clock, weeks, saved):  # noqa: F811
    reviewer.pull(1, reports=[report(week=77)])
    first = queue.waiting()
    start_worker()
    done(first)
    clock.time = WEEK_END + timedelta(hours=1)
    reviewer.pull(2, reports=[report(week=(5, at(NEXT_WEEK_END)))])
    done(queue.waiting(2))
    assert weeks() == [(WEEK_END, 77), (NEXT_WEEK_END, 5)]
    assert saved() == {WEEK: (5, NEXT_WEEK_END, clock())}


# @scenario subscription-limits :: Week without a review
def test_a_week_without_a_review(queue, reviewer, start_worker, clock, weeks):  # noqa: F811
    reviewer.pull(1, reports=[report(week=77)])
    first = queue.waiting()
    start_worker()
    done(first)
    clock.time = NEXT_WEEK_END + timedelta(hours=1)
    end = NEXT_WEEK_END + timedelta(days=7)
    reviewer.pull(2, reports=[report(week=(5, at(end)))])
    done(queue.waiting(2))
    assert weeks() == [(WEEK_END, 77), (end, 5)]


def test_the_history_keeps_the_highest_percentage(save, clock, session, weeks, saved):
    save(week=63)
    queue_limits.save_answer(session, clock(), {"answered": True} | limits(week=40))
    session.commit()
    assert (saved()[WEEK][0], weeks()) == (40, [(WEEK_END, 63)])
