"""The queue: how reviews come in, change places, start and end. Without HTTP and without the worker."""
import threading
import time
from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa
from platform_api.db.models import PullRequest, PullRequestState, Repository, Review, ReviewState
from platform_api.queue import changes
from platform_api.queue.changes import FoundCommit, NotFound, Refused, Result
from platform_api.queue.dispatch import dispatch
from sqlalchemy.orm import Session

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
PUBLISHED = Result(published_at=datetime(2026, 1, 10, 12, tzinfo=UTC), url="https://github.com/acme/shop/pull/1#r1",
                   ready=False, risk="low", summary="One problem", model="opus", duration_seconds=12.5)


class Queue:
    """The queue of one test: every action is one committed transaction at the time of the steered clock."""

    def __init__(self, session, clock):
        self.session, self.clock = session, clock

    def do(self, change, *args, **options):
        """`change(session, *args, now, ...)`, committed."""
        result = change(self.session, *args, self.clock(), **options)
        self.session.commit()
        return result

    def finish(self, review, result=PUBLISHED, **options):
        return self.do(changes.finish_done, review.id, result=result, **options)

    def pull_request(self, number=1, repository="acme/shop", head="a", **values):
        """A pull request that is not in the queue. Its repository is on."""
        found = self.session.scalar(sa.select(Repository).filter_by(name=repository))
        found = found or Repository(name=repository, installed_at=self.clock())
        pull_request = PullRequest(repository=found, number=number, title=f"Change {number}", author="ben",
                                   head_sha=head, opened_at=self.clock(), **values)
        self.session.add(pull_request)
        self.session.commit()
        return pull_request

    def commit(self, pull_request, head, quiet=0, **options):
        """A new commit was reported. `quiet` is the quiet time in minutes."""
        not_before = self.clock() + timedelta(minutes=quiet) if quiet else None
        return self.do(changes.put_in, pull_request.id, head, not_before=not_before, **options)

    def waiting(self, number=1, repository="acme/shop", **options):
        """A new pull request with its waiting review."""
        pull_request = self.pull_request(number, repository)
        return self.commit(pull_request, "a", **options)

    def dispatch(self, max_parallel=1):
        ids = dispatch(self.session, self.clock(), max_parallel)
        self.session.commit()
        return ids

    def start(self, review):
        """Starts the review and its attempt, as the worker does. The review must be the next one."""
        assert self.dispatch(10) == [review.id]
        return self.do(changes.start_attempt, review.id)

    def running(self, number=1, repository="acme/shop"):
        review = self.waiting(number, repository)
        self.start(review)
        return review

    def fail(self, review, times=1):
        """`times` attempts of a running review fail, with the pause between them."""
        for turn in range(times):
            if turn:
                self.clock.advance(minutes=5)
                self.start(review)
            self.do(changes.fail_attempt, review.id, error=f"error {turn + 1}")
        return review

    def rows(self, pull_request):
        """The reviews of a pull request, the oldest first, as (commit, state)."""
        self.session.expire_all()
        return [(row.head_sha, row.state) for row in self.reviews(pull_request)]

    def reviews(self, pull_request):
        reviews = sa.select(Review).filter_by(pull_request_id=pull_request.id).order_by(Review.id)
        return self.session.scalars(reviews).all()


@pytest.fixture
def queue(session, clock):
    return Queue(session, clock)


def together(engine, first, second):
    """Runs two changes on two connections: `second` starts while the transaction of `first` is open, and `first`
    commits when `second` waits for a lock or has ended. Gives both results; an error is a result too."""
    results = {}

    def run_second():
        with Session(engine, expire_on_commit=False) as session:
            session.execute(sa.text("SET application_name = 'second'"))
            try:
                results["second"] = second(session)
                session.commit()
            except Exception as error:
                results["second"] = error

    with Session(engine, expire_on_commit=False) as session, engine.connect() as observer:
        observer = observer.execution_options(isolation_level="AUTOCOMMIT")
        results["first"] = first(session)
        session.flush()
        thread = threading.Thread(target=run_second)
        thread.start()
        blocked = sa.text("SELECT count(*) FROM pg_stat_activity WHERE application_name = 'second' "
                          "AND wait_event_type = 'Lock' AND datname = current_database()")
        deadline = time.monotonic() + 10
        while thread.is_alive() and not observer.scalar(blocked):
            assert time.monotonic() < deadline, "the second change neither ended nor waited for a lock"
            time.sleep(0.01)
        session.commit()
        thread.join(10)
        assert not thread.is_alive()
    return results["first"], results["second"]


# A pull request is in the queue once


# @scenario review-queue :: Commit during the review
def test_commits_during_a_review_lead_to_one_review_of_the_last_commit(queue):
    review = queue.running()
    pull_request = review.pull_request
    queue.commit(pull_request, "b")
    queue.commit(pull_request, "c")
    assert queue.rows(pull_request) == [("a", RUNNING)]
    assert queue.session.scalar(sa.select(Review.cancel_requested_at)) is None

    assert queue.do(changes.mark_publishing, review.id) is True
    queue.finish(review)

    assert queue.rows(pull_request) == [("a", DONE), ("c", WAITING)]
    assert queue.reviews(pull_request)[1].attempt_count == 0


# @scenario review-queue :: Commit between two attempts
def test_commit_between_two_attempts_replaces_the_review(queue):
    review = queue.fail(queue.running(), times=2)
    assert (review.state, review.attempt_count) == (WAITING, 2)

    queue.commit(review.pull_request, "b")

    assert queue.rows(review.pull_request) == [("a", CANCELLED), ("b", WAITING)]
    earlier, newer = queue.reviews(review.pull_request)
    assert (earlier.cancel_reason, earlier.cancelled_by) == ("A newer commit came", None)
    assert [attempt.error for attempt in earlier.attempts] == ["error 1", "error 2"]
    assert earlier.finished_at == queue.clock()
    assert (newer.attempt_count, newer.attempts) == (0, [])


# @scenario review-queue :: Attempt fails after a new commit
@pytest.mark.parametrize("attempts", [1, 3])
def test_failed_attempt_after_a_new_commit_ends_the_review(queue, attempts):
    review = queue.running()
    if attempts > 1:
        queue.fail(review, times=attempts - 1)
        queue.clock.advance(minutes=5)
        queue.start(review)
    queue.commit(review.pull_request, "b")

    queue.do(changes.fail_attempt, review.id, error="last error")

    assert queue.rows(review.pull_request) == [("a", CANCELLED), ("b", WAITING)]
    earlier, newer = queue.reviews(review.pull_request)
    assert (earlier.cancel_reason, earlier.attempt_count) == ("A newer commit came", attempts)
    assert earlier.attempts[-1].error == "last error"
    assert newer.attempt_count == 0
    assert queue.dispatch() == [newer.id]


def test_repeated_event_changes_nothing(queue):
    review = queue.waiting(quiet=5)
    end = review.not_before
    queue.clock.advance(minutes=3)
    assert queue.commit(review.pull_request, "a", quiet=5).id == review.id
    assert queue.rows(review.pull_request) == [("a", WAITING)]
    assert review.not_before == end


def test_second_commit_starts_the_quiet_time_again(queue):
    review = queue.waiting(quiet=5)
    queue.clock.advance(minutes=3)
    second = queue.commit(review.pull_request, "b", quiet=5)
    assert queue.rows(review.pull_request) == [("a", CANCELLED), ("b", WAITING)]
    assert second.not_before == queue.clock() + timedelta(minutes=5)


def test_review_after_a_running_one_keeps_the_quiet_time_of_its_commit(queue):
    review = queue.running()
    queue.commit(review.pull_request, "b", quiet=5)
    end = queue.clock() + timedelta(minutes=5)
    queue.clock.advance(minutes=2)
    queue.commit(review.pull_request, "b", quiet=5)  # the timer finds the same commit
    queue.finish(review)

    newer = queue.reviews(review.pull_request)[1]
    assert newer.not_before == end
    assert queue.dispatch() == []
    queue.clock.advance(minutes=3)
    assert queue.dispatch() == [newer.id]


def test_commit_that_is_taken_back_during_the_review_leads_to_no_other_review(queue):
    review = queue.running()
    queue.commit(review.pull_request, "b", quiet=5)
    queue.commit(review.pull_request, "a", quiet=5)
    queue.finish(review)
    assert queue.rows(review.pull_request) == [("a", DONE)]


def test_reviewer_that_read_a_newer_commit_leaves_no_review_of_the_old_one(queue):
    review = queue.running()
    queue.finish(review, head_sha="b")  # before the event about "b"
    assert queue.rows(review.pull_request) == [("b", DONE)]
    assert queue.commit(review.pull_request, "b") is None
    assert queue.rows(review.pull_request) == [("b", DONE)]


@pytest.mark.parametrize("state", [PullRequestState.CLOSED, PullRequestState.MERGED])
def test_closed_pull_request_gets_no_review_after_the_running_one(queue, state):
    review = queue.running()
    queue.commit(review.pull_request, "b")
    review.pull_request.state = state
    queue.session.commit()
    queue.finish(review)
    assert queue.rows(review.pull_request) == [("a", DONE)]


@pytest.mark.parametrize("change", [{"state": PullRequestState.CLOSED}, {"is_on": False}, {"removed": True}])
def test_commit_is_not_put_in_when_it_cannot_be_reviewed(queue, change):
    pull_request = queue.pull_request()
    if "state" in change:
        pull_request.state = change["state"]
    elif "is_on" in change:
        pull_request.repository.is_on = False
    else:
        pull_request.repository.removed_at = queue.clock()
    queue.session.commit()
    assert queue.commit(pull_request, "b") is None
    assert queue.rows(pull_request) == []
    assert pull_request.head_sha == "b"


def test_commit_that_a_team_lead_cancelled_is_not_put_in_again(queue):
    review = queue.waiting()
    queue.do(changes.cancel, review.id, login="anna")
    assert queue.commit(review.pull_request, "a") is None
    assert queue.commit(review.pull_request, "b").head_sha == "b"
    assert queue.commit(review.pull_request, "a") is None  # a force push back to the cancelled commit
    assert queue.rows(review.pull_request) == [("a", CANCELLED), ("b", CANCELLED)]


def test_commit_of_a_closed_pull_request_is_put_in_again_after_the_reopening(queue):
    review = queue.waiting()
    assert queue.do(changes.cancel_waiting, review.pull_request_id,
                    reason=changes.PULL_REQUEST_CLOSED).id == review.id
    assert (review.state, review.cancel_reason) == (CANCELLED, "The pull request was closed")
    assert queue.commit(review.pull_request, "a").state == WAITING


def test_cancel_waiting_leaves_a_running_review_alone(queue):
    review = queue.running()
    assert queue.do(changes.cancel_waiting, review.pull_request_id, reason=changes.PULL_REQUEST_CLOSED) is None
    assert queue.rows(review.pull_request) == [("a", RUNNING)]
    assert review.cancel_requested_at is None


def test_commit_with_three_failures_is_not_put_in_again(queue):
    review = queue.fail(queue.running(), times=3)
    assert review.state == FAILED
    assert queue.commit(review.pull_request, "a") is None
    assert queue.commit(review.pull_request, "b").attempt_count == 0


def test_request_stays_with_the_pull_request_when_a_commit_comes(queue):
    draft = queue.pull_request(draft=True)
    asked = queue.do(changes.request_review, draft.id, login="anna").review
    requested_at = asked.requested_at
    queue.clock.advance(minutes=1)
    newer = queue.commit(draft, "b", selected=False)
    assert queue.rows(draft) == [("a", CANCELLED), ("b", WAITING)]
    assert (newer.requested_at, newer.requested_by) == (requested_at, "anna")


def test_request_stays_with_the_pull_request_when_a_commit_comes_during_the_review(queue):
    review = queue.do(changes.request_review, queue.pull_request().id, login="anna").review
    requested_at = review.requested_at
    queue.start(review)
    queue.clock.advance(minutes=1)
    queue.commit(review.pull_request, "b")
    queue.fail(review)
    earlier, newer = queue.reviews(review.pull_request)
    assert (earlier.state, newer.state, newer.head_sha) == (CANCELLED, WAITING, "b")
    assert (newer.requested_at, newer.requested_by) == (requested_at, "anna")


def test_commit_of_a_skipped_pull_request_is_not_put_in(queue):
    draft = queue.pull_request(draft=True)
    assert queue.commit(draft, "b", selected=False) is None
    assert (queue.rows(draft), draft.head_sha) == ([], "b")


def test_two_events_at_the_same_time_lead_to_one_review(queue, engine, clock):
    pull_request = queue.pull_request()
    first, second = together(engine, lambda s: changes.put_in(s, pull_request.id, "a", clock()),
                             lambda s: changes.put_in(s, pull_request.id, "a", clock()))
    assert first.id == second.id
    assert queue.rows(pull_request) == [("a", WAITING)]


def test_two_commits_at_the_same_time_lead_to_one_waiting_review(queue, engine, clock):
    pull_request = queue.pull_request()
    together(engine, lambda s: changes.put_in(s, pull_request.id, "b", clock()),
             lambda s: changes.put_in(s, pull_request.id, "c", clock()))
    assert queue.rows(pull_request) == [("b", CANCELLED), ("c", WAITING)]


@pytest.mark.parametrize("commit_first", [True, False])
def test_commit_while_a_review_finishes_is_not_lost(queue, engine, clock, commit_first):
    review = queue.running()
    pull_request = review.pull_request
    both = [lambda s: changes.put_in(s, pull_request.id, "b", clock()),
            lambda s: changes.finish_done(s, review.id, clock(), PUBLISHED)]
    together(engine, *(both if commit_first else reversed(both)))
    assert queue.rows(pull_request) == [("a", DONE), ("b", WAITING)]


def test_event_while_the_repository_is_turned_off_leaves_nothing_in_the_queue(queue, engine, clock):
    pull_request = queue.pull_request()
    _, put_in = together(engine, lambda s: changes.turn_off_repository(s, pull_request.repository_id, clock()),
                         lambda s: changes.put_in(s, pull_request.id, "a", clock()))
    assert put_in is None
    assert queue.rows(pull_request) == []


# The order of the queue is fixed


def order(queue):
    """The pull requests in the order in which they start, one after the other."""
    numbers = []
    while ids := queue.dispatch():
        [review] = [queue.session.get_one(Review, id) for id in ids]
        numbers.append(review.pull_request.number)
        queue.do(changes.start_attempt, review.id)
        queue.finish(review)
    return numbers


# @scenario review-queue :: Order of arrival
def test_first_review_starts_first(queue):
    first = queue.waiting(9, "acme/shop")
    queue.clock.advance(seconds=1)
    second = queue.waiting(2, "acme/blog")
    assert queue.dispatch(1) == [first.id]
    assert (first.state, second.state) == (RUNNING, WAITING)


# @scenario review-queue :: Several pull requests from one run of the timer
def test_one_run_of_the_timer_puts_the_lower_number_first(queue):
    seven, three = queue.pull_request(7), queue.pull_request(3)
    found = [FoundCommit(seven.id, "a"), FoundCommit(three.id, "a")]
    reviews = queue.do(changes.put_in_all, seven.repository_id, found)
    assert [review.pull_request.number for review in reviews] == [3, 7]
    assert order(queue) == [3, 7]


# @scenario review-queue :: Requested review goes first
def test_requested_review_starts_before_the_others(queue):
    queue.waiting(1)
    queue.waiting(2)
    queue.clock.advance(minutes=1)
    asked = queue.do(changes.request_review, queue.pull_request(3).id, login="anna")
    assert asked.created
    assert order(queue) == [3, 1, 2]


# @scenario review-queue :: Two requests
def test_requested_reviews_start_in_the_order_of_the_requests(queue):
    nine, four = queue.pull_request(9), queue.waiting(4).pull_request
    queue.do(changes.request_review, nine.id, login="anna")
    queue.clock.advance(seconds=1)
    queue.do(changes.request_review, four.id, login="anna")
    assert order(queue) == [9, 4]


# @scenario review-queue :: Request ends a pause
@pytest.mark.parametrize("pause", ["quiet time", "next attempt"])
def test_request_ends_the_pause(queue, pause):
    review = queue.waiting(quiet=5) if pause == "quiet time" else queue.fail(queue.running(), times=2)
    attempts = len(review.attempts)
    assert queue.dispatch() == []

    asked = queue.do(changes.request_review, review.pull_request_id, login="anna")

    assert (asked.review.id, asked.created) == (review.id, False)
    assert (review.attempt_count, len(review.attempts)) == (0, attempts)
    assert queue.dispatch() == [review.id]
    assert queue.do(changes.start_attempt, review.id).number == attempts + 1
    assert review.attempt_count == 1


# @scenario review-queue :: Quiet time does not hold others
@pytest.mark.parametrize("repository", ["acme/shop", "acme/blog"])
def test_quiet_time_does_not_hold_the_next_review(queue, repository):
    first = queue.waiting(1, quiet=5)
    queue.clock.advance(seconds=1)
    second = queue.waiting(2, repository)
    assert queue.dispatch(1) == [second.id]
    assert first.state == WAITING


def test_review_keeps_its_place_between_two_attempts(queue):
    first = queue.running(1)
    queue.clock.advance(seconds=1)
    second = queue.waiting(2)
    queue.fail(first)
    queue.clock.advance(minutes=5)
    assert queue.dispatch(1) == [first.id]
    assert second.state == WAITING


# The number of running reviews is limited


# @scenario review-queue :: All places are taken
def test_not_more_reviews_run_than_the_limit(queue):
    reviews = [queue.waiting(1, name) for name in ("acme/shop", "acme/blog", "acme/docs")]
    assert queue.dispatch(2) == [reviews[0].id, reviews[1].id]
    assert queue.dispatch(2) == []
    assert [review.state for review in reviews] == [RUNNING, RUNNING, WAITING]


# @scenario review-queue :: Two pull requests of one repository
def test_one_review_of_a_repository_runs(queue):
    first, second = queue.waiting(1), queue.waiting(2)
    assert queue.dispatch(2) == [first.id]
    assert queue.dispatch(2) == []
    assert (first.state, second.state) == (RUNNING, WAITING)


# @scenario review-queue :: Limit is raised
def test_raised_limit_starts_the_next_review(queue):
    first, second = queue.waiting(1, "acme/shop"), queue.waiting(1, "acme/blog")
    assert queue.dispatch(1) == [first.id]
    assert queue.dispatch(1) == []
    assert queue.dispatch(2) == [second.id]
    assert (first.state, second.state) == (RUNNING, RUNNING)


def test_two_dispatches_at_the_same_time_keep_the_limit(queue, engine, clock):
    first, second = queue.waiting(1, "acme/shop"), queue.waiting(1, "acme/blog")
    assert together(engine, lambda s: dispatch(s, clock(), 1), lambda s: dispatch(s, clock(), 1)) == ([first.id], [])
    queue.session.expire_all()
    assert (first.state, second.state) == (RUNNING, WAITING)


@pytest.mark.parametrize("change", [{"is_on": False}, {"removed_at": "now"}])
def test_nothing_starts_in_a_repository_that_is_off_or_removed(queue, change):
    review = queue.waiting()
    repository = review.pull_request.repository
    if "is_on" in change:
        repository.is_on = False
    else:
        repository.removed_at = queue.clock()
    queue.session.commit()
    assert queue.dispatch() == []
    assert review.state == WAITING


def test_lost_message_is_sent_again_until_the_review_is_started(queue):
    review = queue.waiting()
    assert queue.dispatch() == [review.id]
    queue.clock.advance(seconds=29)
    assert queue.dispatch() == []
    queue.clock.advance(seconds=1)
    assert queue.dispatch() == [review.id]
    assert queue.dispatch() == []

    assert queue.do(changes.start_attempt, review.id).number == 1
    assert queue.do(changes.start_attempt, review.id) is None  # the second message
    assert len(review.attempts) == 1
    queue.clock.advance(minutes=1)
    assert queue.dispatch() == []


# The end of an attempt


def test_failed_attempt_waits_five_minutes(queue):
    review = queue.running()
    queue.do(changes.mark_publishing, review.id)
    queue.fail(review)
    assert (review.state, review.attempt_count, review.error) == (WAITING, 1, "error 1")
    assert review.not_before == queue.clock() + timedelta(minutes=5)
    assert (review.claimed_at, review.heartbeat_at, review.publishing_at, review.finished_at) == (None,) * 4
    assert review.attempts[0].finished_at == queue.clock()


def test_third_failed_attempt_ends_the_review(queue):
    review = queue.fail(queue.running(), times=3)
    assert (review.state, review.attempt_count, review.error) == (FAILED, 3, "error 3")
    assert review.finished_at == queue.clock()


def test_interrupted_attempt_can_go_back_without_a_pause(queue):
    review = queue.running()
    queue.do(changes.fail_attempt, review.id, error="The server stopped during the review", pause=None)
    assert (review.state, review.attempt_count) == (WAITING, 1)
    assert queue.dispatch() == [review.id]


def test_done_after_a_failure_holds_no_error(queue):
    review = queue.fail(queue.running())
    review.status_pending = True
    queue.clock.advance(minutes=5)
    queue.start(review)
    queue.finish(review)
    assert (review.state, review.error, review.status_pending) == (DONE, None, False)
    assert Result(**{name: getattr(review, name) for name in Result.__dataclass_fields__}) == PUBLISHED
    assert [attempt.error for attempt in review.attempts] == ["error 1", None]
    assert review.finished_at == review.attempts[1].finished_at == queue.clock()


@pytest.mark.parametrize(("change", "reason"), [("off", "The repository was turned off"),
                                                ("closed", "The pull request was closed")])
def test_failed_attempt_does_not_wait_when_nothing_would_start_it(queue, change, reason):
    review = queue.running()
    review.status_pending = True
    if change == "off":
        queue.do(changes.turn_off_repository, review.pull_request.repository_id)
    else:
        review.pull_request.state = PullRequestState.CLOSED
    assert review.state == RUNNING
    queue.fail(review)
    assert (review.state, review.cancel_reason, review.status_pending) == (CANCELLED, reason, True)


@pytest.mark.parametrize(("finish", "options"), [
    ("finish_done", {"result": PUBLISHED}), ("finish_cancelled", {"reason": changes.SKIP_RULE}),
    ("fail_attempt", {"error": "x"})])
def test_only_a_running_review_can_finish(queue, finish, options):
    review = queue.waiting()
    with pytest.raises(Refused, match="^The review is not running$"):
        queue.do(getattr(changes, finish), review.id, **options)
    assert review.state == WAITING


def test_rule_at_the_start_cancels_the_review(queue):
    review = queue.running()
    queue.do(changes.finish_cancelled, review.id, reason=changes.SKIP_RULE)
    assert (review.state, review.cancel_reason) == (CANCELLED, "A skip rule covers the pull request")
    assert queue.commit(review.pull_request, "a").state == WAITING  # it does not block the commit


# Cancel


def test_cancel_of_a_waiting_review(queue):
    review = queue.waiting()
    assert queue.do(changes.cancel, review.id, login="anna").state == CANCELLED
    assert (review.cancelled_by, review.cancel_reason, review.status_pending) == ("anna", None, False)
    assert review.finished_at == queue.clock()


def test_cancel_between_two_attempts_keeps_the_pending_status_for_the_worker(queue):
    review = queue.running()
    review.status_pending = True
    queue.fail(review)
    queue.do(changes.cancel, review.id, login="anna")
    assert (review.state, review.status_pending) == (CANCELLED, True)


def test_cancel_of_a_running_review_waits_for_the_worker(queue):
    review = queue.running()
    assert queue.do(changes.cancel, review.id, login="anna").state == RUNNING
    assert review.cancel_requested_at == queue.clock()
    queue.do(changes.cancel, review.id, login="ben")  # the first cancel counts
    assert queue.do(changes.mark_publishing, review.id) is False
    queue.do(changes.finish_cancelled, review.id)
    assert (review.state, review.cancelled_by) == (CANCELLED, "anna")


@pytest.mark.parametrize("end", ["failed", "nothing to publish"])
def test_cancel_wins_over_an_end_without_a_publication(queue, end):
    review = queue.running()
    queue.do(changes.cancel, review.id, login="anna")
    if end == "failed":
        queue.do(changes.fail_attempt, review.id, error="killed")
    else:
        queue.finish(review, Result(note="Only the base branch was merged in"))
    assert (review.state, review.cancelled_by, review.note) == (CANCELLED, "anna", None)


def test_published_review_is_done_although_a_cancel_came(queue):
    review = queue.running()
    queue.do(changes.cancel, review.id, login="anna")
    queue.finish(review)  # found on GitHub after a restart
    assert (review.state, review.cancelled_by, review.cancel_requested_at) == (DONE, None, None)


def test_cancelled_review_does_not_start_when_its_message_arrives(queue):
    review = queue.waiting()
    queue.dispatch()
    queue.do(changes.cancel, review.id, login="anna")
    assert queue.do(changes.start_attempt, review.id) is None
    assert (review.state, review.cancelled_by, review.attempts) == (CANCELLED, "anna", [])


def test_commit_that_came_during_a_cancelled_review_is_reviewed(queue):
    review = queue.running()
    queue.commit(review.pull_request, "b")
    queue.do(changes.cancel, review.id, login="anna")
    queue.do(changes.finish_cancelled, review.id)
    assert queue.rows(review.pull_request) == [("a", CANCELLED), ("b", WAITING)]


def test_cancel_errors(queue):
    review = queue.running()
    queue.do(changes.mark_publishing, review.id)
    with pytest.raises(Refused, match="^The review is published already$"):
        queue.do(changes.cancel, review.id, login="anna")
    queue.finish(review)
    with pytest.raises(Refused, match="^The review is finished$"):
        queue.do(changes.cancel, review.id, login="anna")
    with pytest.raises(NotFound):
        queue.do(changes.cancel, 999, login="anna")
    assert review.state == DONE


@pytest.mark.parametrize("cancel_first", [True, False])
def test_either_the_cancel_or_the_publishing_wins(queue, engine, clock, cancel_first):
    review = queue.running()
    both = [lambda s: changes.cancel(s, review.id, clock(), login="anna"),
            lambda s: changes.mark_publishing(s, review.id, clock())]
    first, second = together(engine, *(both if cancel_first else reversed(both)))
    queue.session.expire_all()
    if cancel_first:
        assert second is False
        assert (review.cancelled_by, review.publishing_at) == ("anna", None)
    else:
        assert first is True
        assert str(second) == "The review is published already"
        assert (review.cancel_requested_at, review.publishing_at) == (None, clock())


def test_cancel_while_the_result_is_saved_waits_and_is_refused(queue, engine, clock):
    review = queue.running()
    _, cancelled = together(engine, lambda s: changes.finish_done(s, review.id, clock(), PUBLISHED),
                            lambda s: changes.cancel(s, review.id, clock(), login="anna"))
    assert str(cancelled) == "The review is finished"
    assert queue.rows(review.pull_request) == [("a", DONE)]


@pytest.mark.parametrize("cancel_first", [True, False])
def test_cancel_and_dispatch_at_the_same_time(queue, engine, clock, cancel_first):
    review = queue.waiting()
    both = [lambda s: changes.cancel(s, review.id, clock(), login="anna"), lambda s: dispatch(s, clock(), 1)]
    first, second = together(engine, *(both if cancel_first else reversed(both)))
    queue.session.expire_all()
    if cancel_first:
        assert (second, review.state) == ([], CANCELLED)
    else:
        assert (first, second.state) == ([review.id], RUNNING)
        assert (review.state, review.cancelled_by) == (RUNNING, "anna")


# Request and repeat


def test_request_errors(queue):
    running, closed = queue.running(1), queue.pull_request(2, state=PullRequestState.MERGED)
    off, removed = queue.pull_request(1, "acme/off"), queue.pull_request(1, "acme/removed")
    off.repository.is_on = False
    removed.repository.removed_at = queue.clock()
    queue.session.commit()
    for id, error, text in [(running.pull_request_id, Refused, "A review of this pull request is running"),
                            (closed.id, Refused, "The pull request is not open"),
                            (off.id, Refused, "The repository is off"),
                            (removed.id, NotFound, "The repository does not exist"),
                            (999, NotFound, "The pull request does not exist")]:
        with pytest.raises(error, match=f"^{text}$"):
            queue.do(changes.request_review, id, login="anna")
    assert queue.session.scalar(sa.select(sa.func.count()).select_from(Review)) == 1


def test_request_reviews_a_cancelled_commit_again(queue):
    review = queue.waiting()
    queue.do(changes.cancel, review.id, login="anna")
    asked = queue.do(changes.request_review, review.pull_request_id, login="anna")
    assert (asked.created, asked.review.head_sha, asked.review.attempt_count) == (True, "a", 0)
    assert asked.review.requested_at == queue.clock()


def test_two_requests_at_the_same_time_lead_to_one_review(queue, engine, clock):
    pull_request = queue.pull_request()
    first, second = together(engine, lambda s: changes.request_review(s, pull_request.id, clock(), login="anna"),
                             lambda s: changes.request_review(s, pull_request.id, clock(), login="anna"))
    assert (first.created, second.created) == (True, False)
    assert first.review.id == second.review.id


def test_repeat_of_a_failed_review(queue):
    review = queue.fail(queue.running(), times=3)
    asked = queue.do(changes.repeat_review, review.id, login="anna")
    assert (asked.created, asked.review.state, asked.review.attempt_count) == (True, WAITING, 0)
    assert (review.state, len(review.attempts)) == (FAILED, 3)

    again = queue.do(changes.repeat_review, review.id, login="anna")
    assert (again.created, again.review.id) == (False, asked.review.id)
    with pytest.raises(Refused, match="^The review is not finished$"):
        queue.do(changes.repeat_review, asked.review.id, login="anna")
    with pytest.raises(NotFound):
        queue.do(changes.repeat_review, 999, login="anna")


def test_new_review_of_the_commit_takes_over_the_pending_status(queue):
    review = queue.running()
    review.status_pending = True
    queue.fail(review)
    queue.do(changes.cancel, review.id, login="anna")
    asked = queue.do(changes.request_review, review.pull_request_id, login="anna")
    assert (review.status_pending, asked.review.status_pending) == (True, False)
    queue.dispatch()
    assert (review.status_pending, asked.review.status_pending) == (False, True)


# A repository that is off or removed


def test_turning_a_repository_off_ends_its_waiting_reviews(queue):
    running, waiting = queue.running(1), queue.waiting(2)
    other = queue.waiting(1, "acme/blog")
    ended = queue.do(changes.turn_off_repository, running.pull_request.repository_id)
    assert [review.id for review in ended] == [waiting.id]
    assert (waiting.state, waiting.cancel_reason) == (CANCELLED, "The repository was turned off")
    assert (running.state, running.cancel_requested_at, other.state) == (RUNNING, None, WAITING)
    assert running.pull_request.repository.is_on is False

    queue.commit(running.pull_request, "b")
    queue.finish(running)
    assert queue.rows(running.pull_request) == [("a", DONE)]


def test_removing_a_repository_ends_all_its_reviews(queue):
    running, waiting = queue.running(1), queue.waiting(2)
    running.status_pending = waiting.status_pending = True
    queue.do(changes.remove_repository, running.pull_request.repository_id)
    assert running.pull_request.repository.removed_at == queue.clock()
    assert (waiting.state, waiting.cancel_reason) == (CANCELLED, "The repository was removed")
    assert (running.state, running.cancel_requested_at) == (RUNNING, queue.clock())

    queue.do(changes.finish_cancelled, running.id)
    assert (running.state, running.cancel_reason) == (CANCELLED, "The repository was removed")
    assert (running.status_pending, waiting.status_pending) == (False, False)  # the repository gets no status


def test_unknown_repository_cannot_be_turned_off_or_removed(queue):
    for change in (changes.turn_off_repository, changes.remove_repository):
        with pytest.raises(NotFound):
            queue.do(change, 999)
