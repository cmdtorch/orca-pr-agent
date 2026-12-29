"""The reactions of the bot on a pull request follow the state of its review. The comment and the status about a delay
are in test_late_reviews.py."""
import pytest
import sqlalchemy as sa
from platform_api.db.models import LogEntry, Reaction, ReviewState
from platform_api.queue import changes
from platform_api.worker.worker import Pace
from worker_support import (  # noqa: F401
    failure,
    full_server,
    queue,
    reviewer,
    start_worker,
    until,
    worker_settings,
)

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
EYES, ROCKET = ("the bot", "eyes"), ("the bot", "rocket")


@pytest.fixture
def problems(session):
    def problems():
        session.rollback()
        return session.scalars(sa.select(LogEntry.text).where(LogEntry.problem).order_by(LogEntry.id)).all()
    return problems


def running_with_rocket(reviewer, start_worker, review):  # noqa: F811
    """The worker, while the reviewer works on the review."""
    reviewer.hold("asked")
    worker = start_worker()
    reviewer.wait_for("asked")
    until(lambda: reviewer.reactions() == [ROCKET])
    until(lambda: review.state is RUNNING, review)
    return worker


# A reaction shows the state of the review


# @scenario review-signals :: Review comes into the queue
def test_a_review_comes_into_the_queue(full_server, reviewer, queue):  # noqa: F811
    full_server.start()
    review = queue.waiting()  # the clock stands still, so no pause has to end first
    until(lambda: reviewer.reactions() == [EYES])
    until(lambda: review.pull_request.reaction is Reaction.EYES, review, review.pull_request)
    assert review.state is WAITING
    assert Pace().tick < 30  # seconds between two looks of the product


# @scenario review-signals :: Review starts
def test_a_review_starts(full_server, reviewer, queue):  # noqa: F811
    full_server.start()
    review = queue.waiting()
    until(lambda: reviewer.reactions() == [EYES])
    reviewer.hold("start")
    reviewer.release("asked")  # the place is free
    reviewer.wait_for("start")
    until(lambda: reviewer.reactions() == [ROCKET])
    until(lambda: review.state is RUNNING, review)
    assert reviewer.changed_signals() == ["eyes", "delete eyes", "rocket"]


# @scenario review-signals :: Review ends
@pytest.mark.parametrize("end", [DONE, FAILED, CANCELLED])
def test_a_review_ends(end, queue, reviewer, start_worker, clock):  # noqa: F811
    review = queue.running()
    queue.fail(review, times=2)
    clock.advance(minutes=5)
    if end is FAILED:
        reviewer.pull(1, failures=[failure("third")])
    running_with_rocket(reviewer, start_worker, review)
    if end is CANCELLED:
        queue.do(changes.cancel, review.id, login="anna")
    else:
        reviewer.release("asked")
    until(lambda: review.state is end, review)
    until(lambda: reviewer.reactions() == [])
    until(lambda: review.pull_request.reaction is None, review.pull_request)
    assert len(queue.rows(review.pull_request)) == 1


# @scenario review-signals :: Attempt fails and the review waits again
def test_an_attempt_fails(queue, reviewer, start_worker):  # noqa: F811
    reviewer.pull(1, failures=[failure("overloaded")])
    review = queue.waiting()
    running_with_rocket(reviewer, start_worker, review)
    reviewer.release("asked")
    until(lambda: reviewer.reactions() == [EYES])
    until(lambda: review.state is WAITING, review)
    assert (review.attempt_count, reviewer.changed_signals()[-2:]) == (1, ["delete rocket", "eyes"])


# @scenario review-signals :: Waiting review is cancelled
def test_a_waiting_review_is_cancelled(full_server, reviewer, queue):  # noqa: F811
    full_server.start()
    review = queue.waiting()
    until(lambda: reviewer.reactions() == [EYES])
    queue.do(changes.cancel, review.id, login="anna")
    until(lambda: reviewer.reactions() == [])
    assert queue.rows(review.pull_request) == [("a", CANCELLED)]


# @scenario review-signals :: New commit while the review waits
def test_a_new_commit_while_the_review_waits(full_server, reviewer, queue):  # noqa: F811
    full_server.start()
    review = queue.waiting()
    until(lambda: reviewer.reactions() == [EYES])
    queue.commit(review.pull_request, "b")
    full_server.tick()
    assert queue.rows(review.pull_request) == [("a", CANCELLED), ("b", WAITING)]
    assert (reviewer.reactions(), reviewer.changed_signals()) == ([EYES], ["eyes"])  # it was never away


# @scenario review-signals :: Reaction of a person
def test_the_reaction_of_a_person(queue, reviewer, start_worker):  # noqa: F811
    reviewer.react("eyes", user="ben")
    reviewer.react("eyes")
    queue.waiting()
    reviewer.hold("asked")
    start_worker()
    reviewer.wait_for("asked")
    until(lambda: reviewer.reactions() == [("ben", "eyes"), ROCKET])


# The calls


def test_at_most_five_calls_at_one_time(full_server, reviewer, queue):  # noqa: F811
    """GitHub is slow. The reviews go on all the same."""
    numbers = range(1, 9)
    for number in numbers:
        queue.waiting(number, quiet=30)
    reviewer.hold("signals")
    full_server.start()
    until(lambda: len(reviewer.calls("signals")) == 5)
    reviewer.release("asked")
    until(lambda: full_server.place.state is DONE, full_server.place)
    full_server.running.tick(signals=False)
    assert len(reviewer.calls("signals")) == 5
    reviewer.release("signals")
    until(lambda: all(reviewer.reactions(number) == [EYES] for number in numbers))
    assert reviewer.most_at_once() == (5, 1)


def test_nothing_is_sent_when_nothing_changes(full_server, reviewer, queue):  # noqa: F811
    full_server.start()
    queue.waiting()
    until(lambda: reviewer.reactions() == [EYES])
    full_server.tick()
    before = len(reviewer.calls("signals"))
    full_server.tick(), full_server.tick()
    assert len(reviewer.calls("signals")) == before


def test_the_answer_of_github_was_lost(queue, reviewer, start_worker, clock, problems):  # noqa: F811
    """GitHub has the reaction and the bot does not know it. The next call finds it."""
    review = queue.waiting()
    reviewer.refuses("rocket", done=True)
    worker = running_with_rocket(reviewer, start_worker, review)
    until(lambda: problems() == ["The reaction 🚀 of #1 was not set: GitHub did not answer"])
    worker.tick()
    assert (review.pull_request.reaction, len(reviewer.calls("signals"))) == (None, 1)
    reviewer.accepts("rocket")
    clock.advance(seconds=30)
    until(lambda: review.pull_request.reaction is Reaction.ROCKET, review.pull_request)
    assert (reviewer.reactions(), len(problems())) == ([ROCKET], 1)


def test_the_answer_was_lost_and_the_review_ends(queue, reviewer, start_worker, clock, problems):  # noqa: F811
    """The saved state says that there is no reaction, which is also what is wanted after the end."""
    review = queue.waiting()
    reviewer.refuses("rocket", done=True)
    running_with_rocket(reviewer, start_worker, review)
    until(problems)
    reviewer.release("asked")
    until(lambda: reviewer.reactions() == [])  # at once: another state is wanted than the refused one
    until(lambda: review.state is DONE, review)
    assert len(problems()) == 1


def test_the_pause_grows_up_to_one_hour(full_server, reviewer, queue, clock, problems):  # noqa: F811
    reviewer.breaks("signals", "The App was not accepted", repository="acme/shop")
    full_server.start()
    queue.waiting()

    def calls():
        full_server.tick()
        return len([call for call in reviewer.calls("signals") if call["environment"]["PRBOT_REPO"] == "acme/shop"])

    until(problems)
    expected = 1
    for minutes in (0.5, 1, 2, 4, 8, 16, 32, 60, 60):
        assert calls() == expected
        clock.advance(minutes=minutes, seconds=-1)
        assert calls() == expected
        clock.advance(seconds=1)
        expected += 1
    assert calls() == expected
    assert problems() == ["The reaction 👀 of #1 was not set: The App was not accepted"]
    reviewer.heals("signals", repository="acme/shop")
    clock.advance(hours=1)
    until(lambda: reviewer.reactions() == [EYES])


def test_github_does_not_give_the_reactions(full_server, reviewer, queue, clock, problems):  # noqa: F811
    """What is there is not known then, so the saved state stays."""
    full_server.start()
    review = queue.waiting()
    until(lambda: review.pull_request.reaction is Reaction.EYES, review.pull_request)
    reviewer.refuses("reactions")
    queue.do(changes.cancel, review.id, login="anna")
    until(problems)
    full_server.tick()
    queue.session.expire_all()
    assert review.pull_request.reaction is Reaction.EYES
    assert problems() == ["The reaction 👀 of #1 was not removed: GitHub did not answer"]
    reviewer.accepts("reactions")
    clock.advance(seconds=30)
    until(lambda: reviewer.reactions() == [])


@pytest.mark.parametrize("dry_run", [True, False])
def test_the_settings_switch_the_reactions_off(dry_run, full_server, reviewer, queue, clock, problems):  # noqa: F811
    """The worker does not ask on every look, and sees in an hour that they are on again."""
    if dry_run:
        reviewer.dry_run()
    else:
        full_server.set(reaction="")
    full_server.start()
    queue.waiting()

    def calls():
        full_server.tick()
        return len([call for call in reviewer.calls("signals") if call["environment"]["PRBOT_REPO"] == "acme/shop"])

    assert (calls(), calls(), calls()) == (1, 1, 1)
    clock.advance(hours=1)
    assert calls() == 2
    assert (reviewer.reactions(), problems()) == ([], [])
    (reviewer.folder / "dry-run").unlink(missing_ok=True)
    full_server.set()
    clock.advance(hours=1)
    until(lambda: reviewer.reactions() == [EYES])


def test_a_dry_run_does_not_forget_the_reaction(full_server, reviewer, queue, clock):  # noqa: F811
    """Nothing is read then, so the answer says nothing about the reaction that is there."""
    full_server.start()
    review = queue.waiting()
    until(lambda: review.pull_request.reaction is Reaction.EYES, review.pull_request)
    reviewer.dry_run()
    queue.do(changes.cancel, review.id, login="anna")
    full_server.tick()
    queue.session.expire_all()
    assert (reviewer.reactions(), review.pull_request.reaction) == ([EYES], Reaction.EYES)
    (reviewer.folder / "dry-run").unlink()
    clock.advance(hours=1)
    until(lambda: reviewer.reactions() == [])


def test_a_stop_during_a_call(full_server, reviewer, queue):  # noqa: F811
    """GitHub took the reaction, and the server stopped before it was saved. The review waits again."""
    review = queue.waiting()
    review.pull_request.reaction = Reaction.EYES
    queue.session.commit()
    reviewer.react("rocket")
    full_server.start()
    until(lambda: reviewer.reactions() == [EYES])


def test_a_change_during_a_call(full_server, reviewer, queue):  # noqa: F811
    """The call that runs brings an old state. The next one follows it, without a wait for the next look."""
    reviewer.hold("signals")
    full_server.start()
    review = queue.waiting()
    until(lambda: any(call["environment"]["PRBOT_REPO"] == "acme/shop" for call in reviewer.calls("signals")))
    queue.do(changes.cancel, review.id, login="anna")
    full_server.running.tick(signals=False)
    reviewer.release("signals")
    until(lambda: reviewer.changed_signals() == ["eyes", "delete eyes"])
    assert reviewer.most_at_once()[1] == 1


def test_a_repository_that_is_off_loses_its_reactions(full_server, reviewer, queue):  # noqa: F811
    full_server.start()
    review = queue.waiting()
    until(lambda: reviewer.reactions() == [EYES])
    queue.do(changes.turn_off_repository, review.pull_request.repository_id)
    until(lambda: reviewer.reactions() == [])
