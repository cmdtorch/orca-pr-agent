"""While a limit of the subscription is used up, a comment and a status say on GitHub why a review is late."""
from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa
from platform_api.db.models import LogEntry, Reaction, ReviewState
from platform_api.queue import changes, limits
from platform_api.worker.worker import Pace
from worker_support import (  # noqa: F401
    full_server,
    queue,
    refusal,
    reviewer,
    start_worker,
    until,
    worker_settings,
)

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
EYES, ROCKET = ("the bot", "eyes"), ("the bot", "rocket")
RESET = datetime(2026, 12, 31, 9, tzinfo=UTC)
COMMENT = ("⏳ The review is late: the limit of the Claude subscription is used up. It goes on after "
           "Thu 31 Dec, 09:00 UTC.")
COMMENT_WITHOUT_TIME = ("⏳ The review is late: the limit of the Claude subscription is used up. It goes on when the "
                        "limit resets.")
LATE = ("pending", "⏳ Late: the subscription limit is used up. Goes on after 31 Dec, 09:00 UTC")
LATE_WITHOUT_TIME = ("pending", "⏳ Late: the subscription limit is used up")
PENDING, ENDED = ("pending", "Review in progress"), ("error", "The review was cancelled")


@pytest.fixture
def used_up(session, clock):
    """`used_up(time)`: the weekly limit is used up until then. None: the time is not known."""
    def used_up(resets_at=RESET):
        limits.save_refusal(session, clock(), "week", resets_at)
        session.commit()
    return used_up


@pytest.fixture
def problems(session):
    def problems():
        session.rollback()
        return session.scalars(sa.select(LogEntry.text).where(LogEntry.problem).order_by(LogEntry.id)).all()
    return problems


@pytest.fixture
def late(queue, reviewer, used_up, start_worker):  # noqa: F811
    """`late()`: a review that waits for the limit, with the comment and the status, and the worker."""
    def late():
        used_up()
        review = queue.waiting()
        worker = start_worker()
        until(lambda: list(reviewer.comments().values()) == [COMMENT] and reviewer.statuses() == [LATE])
        worker.tick()  # up to the end of its calls, so all is saved
        return review, worker
    return late


def done(review):
    until(lambda: review.state is DONE, review)


# A late review is explained in a comment


# @scenario review-signals :: Comment about the delay
def test_the_comment_about_the_delay(queue, reviewer, used_up, start_worker):  # noqa: F811
    used_up()
    reviews = [queue.waiting(number) for number in (1, 2, 3)]
    worker = start_worker()
    for review in reviews:
        number = review.pull_request.number
        until(lambda: list(reviewer.comments(number).values()) == [COMMENT])  # noqa: B023
    worker.tick()
    for review in reviews:
        number = review.pull_request.number
        assert (reviewer.reactions(number), reviewer.changed_signals(number)) == ([EYES], ["eyes", "comment"])
        until(lambda: True, review, review.pull_request)
        [(id, text)] = reviewer.comments(number).items()
        assert (review.pull_request.late_comment_id, review.pull_request.late_comment) == (id, text)
        assert review.state is WAITING


# @scenario review-signals :: Pull request during the delay
def test_a_pull_request_during_the_delay(late, queue, reviewer):  # noqa: F811
    late()
    queue.waiting(2)  # the clock stands still, so no pause has to end first
    until(lambda: list(reviewer.comments(2).values()) == [COMMENT])
    assert Pace().tick < 60  # seconds between two looks of the product


# @scenario review-signals :: Comment without a time
def test_the_comment_without_a_time(queue, reviewer, used_up, start_worker):  # noqa: F811
    used_up(None)
    queue.waiting()
    start_worker()
    until(lambda: list(reviewer.comments().values()) == [COMMENT_WITHOUT_TIME])


# @scenario review-signals :: Reset time changes
def test_the_reset_time_changes(late, reviewer, used_up):  # noqa: F811
    late()
    [id] = reviewer.comments()
    used_up(RESET + timedelta(days=5, hours=3, minutes=30))
    new = COMMENT.replace("Thu 31 Dec, 09:00", "Tue 5 Jan, 12:30")
    until(lambda: reviewer.comments() == {id: new})
    assert reviewer.changed_signals() == ["eyes", "comment", "change comment"]
    until(lambda: reviewer.statuses() == [LATE, (LATE[0], LATE[1].replace("31 Dec, 09:00", "5 Jan, 12:30"))])


# @scenario review-signals :: Late review starts
def test_a_late_review_starts(late, reviewer, clock):  # noqa: F811
    review, _ = late()
    reviewer.hold("asked")
    clock.time = RESET
    reviewer.wait_for("asked")
    until(lambda: (reviewer.comments(), reviewer.reactions()) == ({}, [ROCKET]))
    until(lambda: review.pull_request.reaction is Reaction.ROCKET, review, review.pull_request)
    assert (review.state, review.pull_request.late_comment, review.pull_request.late_comment_id) == (
        RUNNING, None, None)


def test_the_texts_stay_after_the_reset_until_the_start(full_server, queue, reviewer, used_up, clock):  # noqa: F811
    """Another review has the only place."""
    full_server.start()
    queue.waiting()
    used_up()
    until(lambda: reviewer.comments() and reviewer.statuses()[-1] == LATE)
    clock.time = RESET
    full_server.tick()
    assert (list(reviewer.comments().values()), reviewer.statuses()[-1]) == ([COMMENT], LATE)
    reviewer.release("asked")
    until(lambda: reviewer.comments() == {})


# @scenario review-signals :: Late review is cancelled
def test_a_late_review_is_cancelled(late, reviewer, queue):  # noqa: F811
    review, _ = late()
    queue.do(changes.cancel, review.id, login="anna")
    until(lambda: (reviewer.comments(), reviewer.reactions()) == ({}, []))
    assert queue.rows(review.pull_request) == [("a", CANCELLED)]


# @scenario review-signals :: Restart with a comment
def test_a_restart_with_a_comment(late, reviewer, start_worker, clock):  # noqa: F811
    review, worker = late()
    comments = reviewer.comments()
    worker.stop()
    clock.advance(minutes=10)
    worker = start_worker()
    worker.tick()
    assert (reviewer.comments(), reviewer.changed_signals()) == (comments, ["eyes", "comment"])
    assert reviewer.statuses() == [LATE]
    clock.time = RESET
    done(review)
    until(lambda: reviewer.comments() == {})


# A signal never stops a review


# @scenario review-signals :: GitHub refuses the reaction
def test_github_refuses_the_reaction(queue, reviewer, start_worker, clock, problems):  # noqa: F811
    reviewer.refuses("rocket", "HTTP 403: not allowed")
    reviewer.hold("asked")
    review = queue.waiting()
    worker = start_worker()
    until(problems)
    clock.advance(minutes=1)
    worker.tick()
    assert len(reviewer.calls("signals")) == 2  # it tries again
    reviewer.release("asked")
    done(review)
    assert (reviewer.reviews, review.url) == (["a"], "https://github.com/acme/shop/pull/1#r1")
    worker.tick()
    assert problems() == ["The reaction 🚀 of #1 was not set: HTTP 403: not allowed"]
    entry = queue.session.scalars(sa.select(LogEntry).where(LogEntry.problem)).one()
    assert (entry.repository.name, entry.pull_request_number) == ("acme/shop", 1)


# @scenario review-signals :: GitHub refuses to delete the comment
def test_github_refuses_to_delete_the_comment(late, reviewer, clock, problems):  # noqa: F811
    review, worker = late()
    reviewer.refuses("delete comment")
    clock.time = RESET
    done(review)
    worker.tick()
    assert list(reviewer.comments().values()) == [COMMENT]
    assert review.pull_request.late_comment == COMMENT
    assert problems() == ["The comment about the delay of #1 was not deleted: GitHub did not answer"]
    reviewer.accepts("delete comment")
    clock.advance(minutes=1)
    until(lambda: reviewer.comments() == {})
    until(lambda: review.pull_request.late_comment is None, review.pull_request)
    assert (len(problems()), reviewer.reactions()) == (1, [])


# @scenario review-signals :: Comment was deleted by a person
def test_a_person_deleted_the_comment(late, reviewer, clock, problems):  # noqa: F811
    review, worker = late()
    reviewer.delete_comments()
    clock.time = RESET
    done(review)
    until(lambda: review.pull_request.late_comment is None and review.pull_request.reaction is None,
          review.pull_request)
    worker.tick()
    assert (reviewer.comments(), problems()) == ({}, [])


# @scenario review-signals :: App was removed
def test_the_app_was_removed(late, reviewer, queue, session, clock, problems):  # noqa: F811
    review, worker = late()

    def calls():
        return len(reviewer.calls("signals")), len(reviewer.calls("status"))

    before = calls()
    reviewer.limits(answered=False, limit="week", resets_at="2026-12-31T09:00:00Z")  # the hourly question
    queue.do(changes.remove_repository, review.pull_request.repository_id)
    for _ in range(3):
        worker.tick()
        clock.advance(hours=1)
    session.expire_all()
    assert (review.state, calls(), problems()) == (CANCELLED, before, [])
    assert (list(reviewer.comments().values()), reviewer.reactions()) == ([COMMENT], [EYES])


def test_the_app_is_removed_during_a_call(late, reviewer, queue, problems):  # noqa: F811
    """GitHub refuses the call then, which is no problem."""
    review, worker = late()
    before = len(reviewer.calls("signals"))
    reviewer.hold("signals")
    reviewer.refuses("reactions", "HTTP 403")
    queue.do(changes.cancel, review.id, login="anna")
    until(lambda: len(reviewer.calls("signals")) > before)
    queue.do(changes.remove_repository, review.pull_request.repository_id)
    reviewer.release("signals")
    worker.tick()
    assert (len(reviewer.calls("signals")), problems()) == (before + 1, [])


# The status about the delay


# @scenario review-status :: Review waits for a limit
def test_the_status_about_the_delay(queue, reviewer, used_up, start_worker):  # noqa: F811
    used_up()
    review = queue.waiting()
    worker = start_worker()
    until(lambda: reviewer.statuses() == [LATE])
    worker.tick(), worker.tick()
    until(lambda: True, review)
    assert (reviewer.statuses(), review.late_status, review.status_pending) == ([LATE], LATE[1], True)
    assert Pace().tick < 60  # seconds between two looks of the product


# @scenario review-status :: Review waits for a limit without a time
def test_the_status_without_a_time(queue, reviewer, used_up, start_worker):  # noqa: F811
    used_up(None)
    queue.waiting()
    start_worker()
    until(lambda: reviewer.statuses() == [LATE_WITHOUT_TIME])


# @scenario review-status :: Repeated review waits for a limit
def test_a_repeated_review_waits_for_a_limit(queue, reviewer, used_up, start_worker, clock):  # noqa: F811
    reviewer.pull(1, review={"verdict": "not ready"})
    first = queue.waiting()
    start_worker()
    done(first)
    assert reviewer.statuses() == [PENDING, ("failure", "The verdict")]
    used_up()
    reviewer.pull(1, review={"verdict": "ready"})
    second = queue.do(changes.repeat_review, first.id, login="anna").review
    until(lambda: reviewer.statuses()[2:] == [LATE])
    clock.time = RESET
    done(second)
    assert reviewer.statuses()[2:] == [LATE, PENDING, ("success", "The verdict")]
    assert (second.late_status, second.status_pending) == (None, False)


# @scenario review-status :: New commit during the delay
def test_a_new_commit_during_the_delay(late, reviewer, queue):  # noqa: F811
    review, _ = late()
    queue.commit(review.pull_request, "b")
    until(lambda: (reviewer.statuses("a"), reviewer.statuses("b")) == ([LATE, ENDED], [LATE]))
    until(lambda: not review.status_pending, review)
    assert (list(reviewer.comments().values()), reviewer.reactions()) == ([COMMENT], [EYES])


# @scenario review-status :: Late review is cancelled by a team lead
def test_a_team_lead_cancels_a_late_review(late, reviewer, queue):  # noqa: F811
    review, _ = late()
    queue.do(changes.cancel, review.id, login="anna")
    until(lambda: reviewer.statuses() == [LATE, ENDED])
    until(lambda: not review.status_pending, review)
    assert (review.state, review.cancelled_by, review.late_status) == (CANCELLED, "anna", None)


def test_a_refused_review_gets_the_status(queue, reviewer, start_worker):  # noqa: F811
    """Its commit has the status of the attempt then."""
    reviewer.pull(1, failures=[refusal("week", "2026-12-31T09:00:00Z")])
    queue.waiting()
    start_worker()
    until(lambda: reviewer.statuses() == [PENDING, LATE])
    until(lambda: list(reviewer.comments().values()) == [COMMENT])


def test_a_review_starts_while_its_late_status_is_sent(queue, reviewer, used_up, start_worker, clock):  # noqa: F811
    """The late status must not replace the one of the review. So only this review waits for the end of the call."""
    reviewer.settings(max_parallel=2)
    reviewer.pull(2, repository="acme/blog", head="b")
    used_up()
    reviewer.hold("status")
    review = queue.waiting()
    worker = start_worker()
    reviewer.wait_for("status")
    clock.time = RESET
    until(lambda: review.state is RUNNING, review)
    other = queue.commit(queue.pull_request(2, "acme/blog", head="b"), "b")
    done(other)
    worker.tick(signals=False)
    assert [call["environment"]["PRBOT_REPO"] for call in reviewer.calls("run")] == ["acme/blog"]
    reviewer.release("status")
    done(review)
    assert reviewer.statuses() == [LATE, PENDING, ("success", "The verdict")]


def test_a_request_while_the_status_of_the_cancel_is_sent(late, reviewer, queue):  # noqa: F811
    """The status `error` of the cancelled review must not replace the one of the new review of the same commit."""
    review, _ = late()
    reviewer.hold("status")
    queue.do(changes.cancel, review.id, login="anna")
    reviewer.wait_for("status")
    queue.do(changes.request_review, review.pull_request_id, login="anna")
    reviewer.release("status")
    until(lambda: reviewer.statuses() == [LATE, ENDED, LATE])
    assert reviewer.most_at_once()[1] == 1


def test_two_pull_requests_with_the_same_commit(queue, reviewer, used_up, start_worker):  # noqa: F811
    used_up()
    reviews = [queue.waiting(1), queue.waiting(2)]
    reviewer.hold("status")
    start_worker()
    until(lambda: len(reviewer.calls("status")) == 2)
    reviewer.release("status")
    until(lambda: [review.late_status for review in reviews] == [LATE[1]] * 2, *reviews)
    assert reviewer.statuses() == [LATE, LATE]


def test_a_late_status_that_waited_too_long(queue, reviewer, used_up, start_worker, clock):  # noqa: F811
    """All places for calls are taken until the reset. The text about the delay is not true then."""
    for number in range(2, 7):
        queue.waiting(number, "acme/blog", quiet=30)
    reviewer.hold("signals")
    worker = start_worker()
    until(lambda: len(reviewer.calls("signals")) == 5)
    used_up()
    review = queue.waiting(1, quiet=60 * 24 * 365)
    worker.tick(signals=False)  # the call for this review waits for its turn
    clock.time = RESET
    reviewer.release("signals")
    until(lambda: reviewer.reactions() == [EYES])
    worker.tick()
    until(lambda: True, review)
    assert (review.state, review.late_status, reviewer.statuses(), reviewer.comments()) == (WAITING, None, [], {})


def test_github_refuses_the_status(queue, reviewer, used_up, start_worker, clock, problems):  # noqa: F811
    """GitHub can have taken it all the same, so a cancel sends the status `error` also then."""
    reviewer.breaks("status")
    used_up()
    review = queue.waiting()
    worker = start_worker()
    until(problems)
    clock.advance(seconds=30)
    worker.tick()
    until(lambda: True, review)
    assert (len(reviewer.calls("status")), review.late_status, review.status_pending) == (2, None, True)
    assert problems() == ["The status about the delay of #1 was not set: GitHub did not answer"]
    assert list(reviewer.comments().values()) == [COMMENT]
    reviewer.set_status("a", *LATE)  # the answer was lost
    reviewer.heals("status")
    queue.do(changes.cancel, review.id, login="anna")
    until(lambda: reviewer.statuses() == [LATE, ENDED])


def test_a_dry_run_sets_no_status(queue, reviewer, used_up, start_worker, clock, problems):  # noqa: F811
    reviewer.dry_run()
    used_up()
    review = queue.waiting()
    worker = start_worker()
    worker.tick(), worker.tick()
    assert (len(reviewer.calls("status")), len(reviewer.calls("signals"))) == (1, 1)
    clock.advance(minutes=59)
    worker.tick()
    assert (len(reviewer.calls("status")), len(reviewer.calls("signals"))) == (1, 1)
    until(lambda: True, review)
    assert (review.late_status, reviewer.statuses(), reviewer.comments(), problems()) == (None, [], {}, [])
