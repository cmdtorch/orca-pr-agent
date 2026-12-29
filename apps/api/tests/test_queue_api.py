"""The list of the queue and the actions of the team leads, from the request to the end of the review. The reviewer is a
stub, and a test that needs the result of an action also runs the worker."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
import sqlalchemy as sa
from github_events import github  # noqa: F401
from platform_api.db.models import LogEntry, Repository, Review, ReviewState, Step, StepName
from platform_api.queue import changes
from platform_api.queue.changes import Refused
from platform_api.queue.dispatch import dispatch
from platform_api.worker.worker import Pace
from test_queue import order, together
from worker_support import (  # noqa: F401
    alive,
    failure,
    full_server,
    queue,
    reviewer,
    start_worker,
    until,
    worker_settings,
)

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
SHOP, OTHER = "acme/shop", "acme/other"
QUEUE, REVIEWS = "/api/v1/queue", "/api/v1/reviews"
PENDING, ENDED = ("pending", "Review in progress"), ("error", "The review was cancelled")
MODEL_TOKEN = "model-token-of-the-test"


@pytest.fixture
def settings(worker_settings):  # noqa: F811
    """The API uses the stub of the reviewer too."""
    return worker_settings


@pytest.fixture
def log(session):
    """`log()`: the actions of the team leads, as (login, text, repository, number of the pull request)."""
    def log():
        session.rollback()
        return [tuple(row) for row in session.execute(
            sa.select(LogEntry.login, LogEntry.text, Repository.name, LogEntry.pull_request_number)
            .outerjoin(LogEntry.repository).where(LogEntry.login.is_not(None)).order_by(LogEntry.id))]
    return log


def ask(client, number=1, repository=SHOP):
    return client.post(REVIEWS, json={"repository": repository, "number": number})


def cancel(client, review_id):
    return client.post(f"{REVIEWS}/{review_id}/cancel")


def repeat(client, review_id):
    return client.post(f"{REVIEWS}/{review_id}/repeat")


def move(client, review_id):
    return client.post(f"{REVIEWS}/{review_id}/move-to-front")


def result(answer):
    return answer.status_code, answer.json()


def error(status, text):
    return status, {"error": {"text": text, "field": None}}


def listed(client):
    """The queue as [(id, state)]."""
    answer = client.get(QUEUE)
    assert answer.status_code == 200, answer.text
    return [(entry["id"], entry["state"]) for entry in answer.json()]


def count_reviews(session):
    session.rollback()
    return session.scalar(sa.select(sa.func.count()).select_from(Review))


def in_state(queue, state, number=1):  # noqa: F811
    """A review of `acme/shop` in this state."""
    if state is WAITING:
        return queue.waiting(number)
    review = queue.running(number)
    if state is DONE:
        queue.finish(review)
    elif state is FAILED:
        queue.fail(review, times=3)
    elif state is CANCELLED:
        queue.do(changes.finish_cancelled, review.id, reason=changes.SKIP_RULE)
    assert review.state is state
    return review


# A team lead sees the queue


# @scenario review-queue :: Queue with entries
def test_the_queue_with_entries(client, queue, clock):  # noqa: F811
    now = clock()
    clock.advance(days=-1)
    failed = queue.fail(queue.running(3, "acme/tools"), times=3)
    clock.time = now
    running = queue.running(1)
    clock.advance(minutes=1)
    waiting = queue.waiting(2, OTHER)
    answer = client.get(QUEUE)
    assert result(answer) == (200, [
        {"id": running.id, "repository": SHOP, "number": 1, "title": "Change 1", "state": "running", "attempts": 1,
         "queued_at": "2026-01-10T12:00:00Z", "requested_by": None, "not_before": None,
         "started_at": "2026-01-10T12:00:00Z", "steps": [], "finished_at": None, "error": None, "cancelled_by": None},
        {"id": waiting.id, "repository": OTHER, "number": 2, "title": "Change 2", "state": "waiting", "attempts": 0,
         "queued_at": "2026-01-10T12:01:00Z", "requested_by": None, "not_before": None, "started_at": None,
         "steps": [], "finished_at": None, "error": None, "cancelled_by": None},
        {"id": failed.id, "repository": "acme/tools", "number": 3, "title": "Change 3", "state": "failed",
         "attempts": 3, "queued_at": "2026-01-09T12:00:00Z", "requested_by": None, "not_before": None,
         "started_at": None, "steps": [], "finished_at": "2026-01-09T12:10:00Z", "error": "error 3",
         "cancelled_by": None}])


def entries(client):
    """The queue as {id: entry}."""
    return {entry["id"]: entry for entry in client.get(QUEUE).json()}


def test_the_steps_of_a_running_review(client, queue, clock, session):  # noqa: F811
    review = queue.waiting()
    clock.advance(minutes=1)
    queue.start(review)
    clock.advance(minutes=1)
    # Two steps of the same time, saved in the wrong order.
    session.add_all([Step(attempt_id=review.attempts[0].id, name=name, at=clock())
                     for name in (StepName.REVIEWER_ASKED, StepName.CODE_READY)])
    session.commit()
    entry = entries(client)[review.id]
    assert (entry["attempts"], entry["queued_at"], entry["started_at"]) == (
        1, "2026-01-10T12:00:00Z", "2026-01-10T12:01:00Z")
    assert entry["steps"] == [{"name": "code ready", "at": "2026-01-10T12:02:00Z"},
                              {"name": "reviewer asked", "at": "2026-01-10T12:02:00Z"}]

    queue.fail(review)
    entry = entries(client)[review.id]
    assert (entry["state"], entry["started_at"], entry["steps"], entry["finished_at"]) == ("waiting", None, [], None)

    clock.advance(minutes=5)
    queue.dispatch()  # the worker has not started the second attempt yet
    entry = entries(client)[review.id]
    assert (entry["state"], entry["attempts"], entry["started_at"], entry["steps"]) == ("running", 1, None, [])

    clock.advance(seconds=1)
    queue.do(changes.start_attempt, review.id)
    entry = entries(client)[review.id]
    assert (entry["attempts"], entry["started_at"], entry["steps"]) == (2, "2026-01-10T12:07:01Z", [])


def test_the_facts_about_waiting_reviews(client, queue, clock):  # noqa: F811
    paused = queue.fail(queue.running(1, "acme/tools"))
    quiet = queue.waiting(2, OTHER, quiet=3)
    asked = queue.do(changes.request_review, queue.pull_request(3).id, login="boris").review
    free = queue.waiting(4)
    found = client.get(QUEUE).json()
    assert [(entry["id"], entry["attempts"], entry["not_before"], entry["requested_by"], entry["error"])
            for entry in found] == [
        (asked.id, 0, None, "boris", None),
        (paused.id, 1, "2026-01-10T12:05:00Z", None, "error 1"),  # it keeps its place in the pause
        (quiet.id, 0, "2026-01-10T12:03:00Z", None, None),
        (free.id, 0, None, None, None)]


def test_the_queue_has_exact_types(client):
    schemas = client.get("/api/v1/openapi.json").json()["components"]["schemas"]
    entry = schemas["QueueEntry"]
    assert sorted(entry["required"]) == sorted(entry["properties"])
    assert entry["properties"]["steps"]["items"] == {"$ref": "#/components/schemas/StepAnswer"}
    assert schemas["StepAnswer"]["properties"]["name"] == {"$ref": "#/components/schemas/StepName"}


def test_the_order_of_the_queue(client, queue, clock):  # noqa: F811
    earlier = queue.fail(queue.running(1), times=3)
    later = queue.fail(queue.running(2), times=3)
    first, second = queue.waiting(3), queue.waiting(4)
    clock.advance(minutes=1)
    third = queue.waiting(5)
    clock.advance(minutes=1)
    asked = [queue.do(changes.request_review, queue.pull_request(7).id, login="anna").review]
    clock.advance(minutes=1)
    asked.append(queue.do(changes.request_review, queue.pull_request(6).id, login="anna").review)
    assert listed(client) == [(review.id, "waiting") for review in [*asked, first, second, third]] + [
        (later.id, "failed"), (earlier.id, "failed")]


# @scenario review-queue :: Empty queue
def test_an_empty_queue(client, sign_in, queue, clock):  # noqa: F811
    assert result(client.get(QUEUE)) == (200, [])
    in_state(queue, DONE, 1)
    in_state(queue, CANCELLED, 2)
    failed = in_state(queue, FAILED, 3)
    clock.advance(days=7)
    client = sign_in("boris")  # the session of anna is about to end
    assert listed(client) == [(failed.id, "failed")]
    clock.advance(seconds=1)
    assert result(client.get(QUEUE)) == (200, [])


def test_the_error_holds_no_token(client, queue, reviewer, start_worker):  # noqa: F811
    reviewer.pull(1, failures=[failure(f"401 for {MODEL_TOKEN}")])
    review = queue.waiting()
    start_worker()
    until(lambda: review.error and review.state is WAITING, review)
    [entry] = client.get(QUEUE).json()
    assert (entry["state"], entry["attempts"], entry["error"]) == ("waiting", 1, "401 for ***")


# @scenario user-access :: Data without a session
def test_the_queue_without_a_session(browser, client, queue):  # noqa: F811
    review = queue.waiting()
    assert result(browser().get(QUEUE)) == error(401, "Sign in first")
    assert listed(client) == [(review.id, "waiting")]


# A team lead asks for a review


# @scenario review-queue :: Requested review of a skipped pull request
def test_ask_for_a_review_of_a_draft(client, queue, reviewer, start_worker, session, log):  # noqa: F811
    queue.pull_request(1)  # the product does not know pull request 3
    reviewer.pull(3, draft=True, skipped=True, selected=False, head="c")
    start_worker()
    answer = ask(client, 3)
    entry = answer.json()
    assert (answer.status_code, entry["repository"], entry["number"], entry["title"]) == (202, SHOP, 3, "Change 3")
    assert (entry["state"], entry["attempts"], entry["error"]) == ("waiting", 0, None)
    review = session.get_one(Review, entry["id"])
    until(lambda: review.state is DONE, review)
    assert (review.head_sha, review.published_at is not None) == ("c", True)
    assert reviewer.reviews == ["c"]
    assert log() == [("anna", "A review was requested", SHOP, 3)]


def test_ask_for_a_review_of_a_reviewed_commit(client, queue, reviewer, start_worker, session):  # noqa: F811
    first = in_state(queue, DONE)
    reviewer.pull(1, reviewed="a", selected=False)
    start_worker()
    answer = ask(client)
    assert (answer.status_code, answer.json()["state"]) == (202, "waiting")
    assert answer.json()["id"] != first.id
    review = session.get_one(Review, answer.json()["id"])
    until(lambda: review.state is DONE, review)
    assert reviewer.reviews == ["a"]


# @scenario review-queue :: Already in the queue
def test_ask_for_a_review_that_waits(client, queue, reviewer, session, log):  # noqa: F811
    review = queue.fail(queue.running(1))
    other = queue.waiting(2, OTHER)
    assert (review.state, review.attempt_count, review.not_before is not None) == (WAITING, 1, True)
    review.queued_at += timedelta(hours=1)  # so that it is not the first one before the request
    session.commit()
    assert listed(client) == [(other.id, "waiting"), (review.id, "waiting")]
    answer = ask(client)
    assert (answer.status_code, answer.json()["id"]) == (200, review.id)
    assert (answer.json()["state"], answer.json()["attempts"]) == ("waiting", 0)
    assert listed(client) == [(review.id, "waiting"), (other.id, "waiting")]
    session.expire_all()
    assert [(attempt.number, attempt.error) for attempt in review.attempts] == [(1, "error 1")]
    assert review.not_before is None
    assert log() == [("anna", "A review was requested", SHOP, 1)]


def test_ask_when_no_event_told_the_new_commit(client, queue, reviewer, session):  # noqa: F811
    old = queue.waiting()
    reviewer.pull(1, head="b")
    answer = ask(client)
    assert (answer.status_code, answer.json()["state"]) == (200, "waiting")
    session.expire_all()
    assert session.get_one(Review, answer.json()["id"]).head_sha == "b"
    assert (old.state, old.cancel_reason) == (CANCELLED, "A newer commit came")
    assert listed(client) == [(answer.json()["id"], "waiting")]


# @scenario review-queue :: Review runs already
def test_ask_for_a_review_that_runs(client, queue, reviewer, session, log):  # noqa: F811
    review = queue.running()
    assert result(ask(client)) == error(409, "A review of this pull request is running")
    assert listed(client) == [(review.id, "running")]
    assert (count_reviews(session), log()) == (1, [])


# @scenario review-queue :: Closed pull request
@pytest.mark.parametrize("state", ["CLOSED", "MERGED"])
def test_ask_for_a_review_of_a_closed_pull_request(client, queue, reviewer, session, state):  # noqa: F811
    queue.pull_request()  # no event has told that it is closed
    reviewer.pull(1, state=state, closed_at="2026-01-10T12:30:00Z")
    assert result(ask(client)) == error(409, "The pull request is not open")
    assert count_reviews(session) == 0


def test_a_waiting_review_ends_when_its_pull_request_is_found_closed(
        client, queue, reviewer, start_worker, session):  # noqa: F811
    reviewer.pull(1, failures=[failure("overloaded")])
    review = queue.waiting()
    start_worker(pace=Pace(tick=60, beat=0.1, watch=0.05))  # only a message wakes the worker
    until(lambda: review.error and review.state is WAITING, review)
    reviewer.pull(1, state="CLOSED", closed_at="2026-01-10T12:30:00Z")
    assert result(ask(client)) == error(409, "The pull request is not open")
    until(lambda: review.state is CANCELLED and not review.status_pending, review)
    assert review.cancel_reason == "The pull request was closed"
    assert reviewer.statuses() == [PENDING, ENDED]


# @scenario review-queue :: Unknown pull request
def test_ask_for_a_review_of_an_unknown_number(client, queue, reviewer, session):  # noqa: F811
    queue.pull_request()
    assert result(ask(client, 9)) == error(404, "The pull request does not exist")
    calls = len(reviewer.calls("select"))
    for number in (0, -1, 2 ** 31, 2 ** 80):
        assert result(ask(client, number)) == error(404, "The pull request does not exist")
    assert len(reviewer.calls("select")) == calls
    assert count_reviews(session) == 0


# @scenario review-queue :: Unknown repository
def test_ask_for_a_review_in_an_unknown_repository(client, queue, reviewer, session, clock):  # noqa: F811
    for repository in ("acme/unknown", "shop", "", "acme/shop\0", "\ud800"):
        body = json.dumps({"repository": repository, "number": 1})  # half of a character is an escape here
        answer = client.post(REVIEWS, content=body, headers={"Content-Type": "application/json"})
        assert result(answer) == error(404, "The repository does not exist")
    queue.pull_request().repository.removed_at = clock()
    session.commit()
    assert result(ask(client)) == error(404, "The repository does not exist")
    assert (count_reviews(session), reviewer.calls("select")) == (0, [])


# @scenario review-queue :: Repository is off
@pytest.mark.parametrize("skip_repos", [None, [SHOP], ["sh*"]])
def test_ask_for_a_review_in_a_repository_that_is_off(
        client, queue, reviewer, session, skip_repos):  # noqa: F811
    """A team lead turned it off, or the server file did."""
    pull_request = queue.pull_request()
    if skip_repos:
        reviewer.settings(skip_repos=skip_repos)
    else:
        queue.do(changes.turn_off_repository, pull_request.repository_id)
    assert result(ask(client)) == error(409, "The repository is off")
    assert (count_reviews(session), reviewer.calls("select")) == (0, [])


@pytest.mark.parametrize("command", ["select", "settings"])
def test_github_does_not_answer(client, queue, reviewer, session, log, command):  # noqa: F811
    finished, waiting = in_state(queue, FAILED, 2), queue.waiting(1)
    reviewer.pull(2)
    reviewer.breaks(command, f"no answer for {MODEL_TOKEN}")
    before = listed(client)
    for answer in (ask(client), repeat(client, finished.id)):
        assert result(answer) == error(502, "The pull request was not read: no answer for ***")
    assert listed(client) == before
    session.expire_all()
    assert (waiting.requested_at, count_reviews(session), log()) == (None, 2, [])


@pytest.mark.parametrize("command", ["select", "settings"])
def test_the_answer_hides_the_path_of_the_key(client, queue, reviewer, settings, command):  # noqa: F811
    queue.pull_request()
    reviewer.breaks(command, f"openssl -sign {settings.github_app_key_file} failed for {MODEL_TOKEN}")
    assert result(ask(client)) == error(502, "The pull request was not read: openssl -sign *** failed for ***")


@pytest.mark.parametrize("body, field", [
    ({"number": 1}, "repository"), ({"repository": SHOP}, "number"), ({"repository": SHOP, "number": "x"}, "number")])
def test_a_wrong_request(client, body, field):
    answer = client.post(REVIEWS, json=body)
    assert (answer.status_code, answer.json()["error"]["field"]) == (422, field)


# A team lead cancels a review


# @scenario review-queue :: Cancel a waiting review
def test_cancel_a_waiting_review(client, full_server, queue, reviewer, session, log):  # noqa: F811
    review = queue.waiting()
    full_server.start()
    answer = cancel(client, review.id)
    assert (answer.status_code, answer.json()["id"]) == (200, review.id)
    assert (answer.json()["state"], answer.json()["cancelled_by"]) == ("cancelled", "anna")
    session.expire_all()
    assert (review.state, review.cancelled_by) == (CANCELLED, "anna")
    full_server.tick()
    assert (reviewer.statuses(), reviewer.calls("status")) == ([PENDING], [])  # the one of `acme/other`
    assert listed(client) == [(full_server.place.id, "running")]
    assert log() == [("anna", "The review was cancelled", SHOP, 1)]


# @scenario review-queue :: Cancel a running review
def test_cancel_a_running_review(client, queue, reviewer, start_worker, session, log):  # noqa: F811
    reviewer.settings(max_parallel=1)
    reviewer.pull(2, repository=OTHER, head="b")
    reviewer.hold("asked")
    review = queue.waiting()
    following = queue.commit(queue.pull_request(2, OTHER, head="b"), "b")
    start_worker(pace=Pace())  # the pauses of the product
    reviewer.wait_for("asked")
    until(lambda: review.status_pending, review)
    start = time.monotonic()
    answer = cancel(client, review.id)
    assert (answer.status_code, answer.json()["id"], answer.json()["cancelled_by"]) == (202, review.id, "anna")
    until(lambda: review.state is CANCELLED, review, seconds=30)
    assert time.monotonic() - start < 30
    assert (review.cancelled_by, review.published_at) == ("anna", None)
    until(lambda: reviewer.statuses() == [PENDING, ENDED])
    until(lambda: following.state is RUNNING, following)
    reviewer.release("asked")
    until(lambda: following.state is DONE, following)
    assert reviewer.reviews == ["b"]
    assert not alive(reviewer.calls("run")[0]["pid"])
    assert log() == [("anna", "The review was cancelled", SHOP, 1)]


# @scenario review-queue :: Too late to cancel
def test_too_late_to_cancel(client, queue, reviewer, start_worker, log):  # noqa: F811
    reviewer.hold("published")
    review = queue.waiting()
    start_worker()
    reviewer.wait_for("published")
    assert reviewer.reviews == ["a"]
    assert result(cancel(client, review.id)) == error(409, "The review is published already")
    reviewer.release("published")
    until(lambda: review.state is not RUNNING, review)
    assert (review.state, review.cancelled_by, log()) == (DONE, None, [])


# @scenario review-queue :: Cancel a finished review
@pytest.mark.parametrize("state", [DONE, FAILED, CANCELLED])
def test_cancel_a_finished_review(client, queue, session, log, state):  # noqa: F811
    review = in_state(queue, state)
    assert result(cancel(client, review.id)) == error(409, "The review is finished")
    session.expire_all()
    assert (review.state, review.cancelled_by, log()) == (state, None, [])


# @scenario review-queue :: Cancel an unknown review
# @scenario review-queue :: Repeat an unknown review
@pytest.mark.parametrize("action", [cancel, repeat])
def test_an_unknown_review(client, queue, reviewer, action):  # noqa: F811
    queue.waiting()
    for review_id in (99, 0, -1, 2 ** 31, 2 ** 80):
        assert result(action(client, review_id)) == error(404, "The review does not exist")
    assert reviewer.calls("select") == []


# @scenario review-queue :: New commit after a cancelled review
def test_a_new_commit_after_a_cancelled_review(
        client, full_server, queue, reviewer, github, session):  # noqa: F811
    review = queue.waiting()
    full_server.start()
    assert cancel(client, review.id).status_code == 200
    reviewer.pull(1, head="b")
    github.pull_request("synchronize", 1, "b")
    until(lambda: len(queue.rows(review.pull_request)) == 2, review)
    assert queue.rows(review.pull_request) == [("a", CANCELLED), ("b", WAITING)]
    new = queue.reviews(review.pull_request)[-1]
    assert listed(client) == [(full_server.place.id, "running"), (new.id, "waiting")]


# @scenario user-access :: Action without a session
def test_cancel_without_a_session(browser, client, queue, reviewer, start_worker):  # noqa: F811
    reviewer.hold("asked")
    review = queue.waiting()
    start_worker()
    reviewer.wait_for("asked")
    assert result(cancel(browser(), review.id)) == error(401, "Sign in first")
    assert listed(client) == [(review.id, "running")]
    reviewer.release("asked")
    until(lambda: review.state is not RUNNING, review)
    assert (review.state, review.cancelled_by, reviewer.reviews) == (DONE, None, ["a"])


# A team lead repeats a review


# @scenario review-queue :: Repeat a failed review
def test_repeat_a_failed_review(client, queue, reviewer, session, log):  # noqa: F811
    failed = in_state(queue, FAILED)
    answer = repeat(client, failed.id)
    entry = answer.json()
    assert (answer.status_code, entry["state"], entry["attempts"], entry["error"]) == (202, "waiting", 0, None)
    assert entry["id"] != failed.id
    assert listed(client) == [(entry["id"], "waiting"), (failed.id, "failed")]
    session.expire_all()
    assert (failed.state, failed.error) == (FAILED, "error 3")
    assert [attempt.error for attempt in failed.attempts] == ["error 1", "error 2", "error 3"]
    assert log() == [("anna", "The review was repeated", SHOP, 1)]


# @scenario review-queue :: Repeat a waiting review
@pytest.mark.parametrize("state", [WAITING, RUNNING])
def test_repeat_a_review_that_is_not_finished(client, queue, reviewer, session, log, state):  # noqa: F811
    review = in_state(queue, state)
    assert result(repeat(client, review.id)) == error(409, "The review is not finished")
    assert listed(client) == [(review.id, state.value)]
    assert (reviewer.calls("select"), log()) == ([], [])


# @scenario review-queue :: Repeat for a closed pull request
def test_repeat_for_a_closed_pull_request(client, queue, reviewer, session):  # noqa: F811
    failed = in_state(queue, FAILED)
    reviewer.pull(1, state="CLOSED", closed_at="2026-01-10T12:30:00Z")
    assert result(repeat(client, failed.id)) == error(409, "The pull request is not open")
    assert count_reviews(session) == 1


# @scenario review-queue :: Repeat an old review
def test_repeat_an_old_review(client, queue, reviewer, log):  # noqa: F811
    old = in_state(queue, DONE)
    other = queue.waiting(2, OTHER)
    newer = queue.commit(old.pull_request, "b")
    reviewer.pull(1, head="b")
    assert listed(client) == [(other.id, "waiting"), (newer.id, "waiting")]
    answer = repeat(client, old.id)
    assert (answer.status_code, answer.json()["id"], answer.json()["state"]) == (200, newer.id, "waiting")
    assert listed(client) == [(newer.id, "waiting"), (other.id, "waiting")]
    assert log() == [("anna", "The review was repeated", SHOP, 1)]


def test_repeat_has_the_conditions_of_a_request(client, queue, reviewer, session, clock):  # noqa: F811
    old = in_state(queue, FAILED)
    queue.commit(old.pull_request, "b")
    reviewer.pull(1, head="b")
    queue.dispatch()
    assert result(repeat(client, old.id)) == error(409, "A review of this pull request is running")
    queue.do(changes.turn_off_repository, old.pull_request.repository_id)
    assert result(repeat(client, old.id)) == error(409, "The repository is off")
    old.pull_request.repository.removed_at = clock()
    session.commit()
    assert result(repeat(client, old.id)) == error(404, "The repository does not exist")


# A team lead moves a review to the front


# @scenario review-pages :: Move a review to the front
def test_move_a_review_to_the_front(client, sign_in, queue, clock, session, log):  # noqa: F811
    boris = sign_in("boris")
    third = queue.fail(queue.running(3))
    clock.advance(seconds=1)
    second = queue.waiting(2, OTHER)
    first = queue.do(changes.request_review, queue.pull_request(1).id, login="anna").review
    third.queued_at += timedelta(hours=1)  # so that it is the last one
    session.commit()
    assert listed(client) == [(first.id, "waiting"), (second.id, "waiting"), (third.id, "waiting")]
    assert third.not_before > clock()
    clock.advance(minutes=1)
    answer = move(boris, third.id)
    assert answer.status_code == 200, answer.text
    assert listed(client) == [(third.id, "waiting"), (first.id, "waiting"), (second.id, "waiting")]
    place_1 = client.get(QUEUE).json()[0]
    assert answer.json() == place_1
    assert (place_1["requested_by"], place_1["attempts"], place_1["not_before"], place_1["error"]) == (
        "boris", 1, None, "error 1")
    assert entries(client)[first.id]["requested_by"] == "anna"
    assert log() == [("boris", "The review was moved to the front", SHOP, 3)]
    assert queue.dispatch(1) == [third.id]


# @scenario review-queue :: Moved review goes before requests
def test_a_moved_review_goes_before_requests(client, queue, reviewer, clock):  # noqa: F811
    review = queue.waiting(7)
    for number in (9, 4):
        reviewer.pull(number)
        clock.advance(minutes=1)
        assert ask(client, number).status_code == 202
    clock.advance(minutes=1)
    assert move(client, review.id).status_code == 200
    assert order(queue) == [7, 9, 4]


def test_a_later_request_goes_after_a_moved_review(client, queue, reviewer, clock):  # noqa: F811
    queue.waiting(1)
    review = queue.waiting(7)
    assert move(client, review.id).status_code == 200  # nobody asked for a review before
    clock.advance(minutes=1)
    reviewer.pull(9)
    assert ask(client, 9).status_code == 202
    assert order(queue) == [7, 9, 1]


def test_a_moved_review_starts_at_once(client, queue, reviewer, start_worker):  # noqa: F811
    review = queue.waiting(1, quiet=30)
    worker = start_worker(pace=Pace(tick=60, beat=0.1, watch=0.05, kill_after=0.5, database_pause=0.05))
    worker.tick()
    assert listed(client) == [(review.id, "waiting")]
    assert move(client, review.id).status_code == 200
    until(lambda: review.state is DONE, review)  # the next pass of the loop comes only after a minute
    assert reviewer.reviews == ["a"]


# @scenario review-pages :: Move a review that started
def test_move_a_review_that_started(client, queue, reviewer, start_worker, session, log):  # noqa: F811
    reviewer.hold("asked")
    review = queue.waiting()
    start_worker()
    reviewer.wait_for("asked")
    assert result(move(client, review.id)) == error(409, "The review does not wait")
    assert listed(client) == [(review.id, "running")]
    reviewer.release("asked")
    until(lambda: review.state is not RUNNING, review)
    assert (review.state, review.requested_by, reviewer.reviews, log()) == (DONE, None, ["a"], [])


@pytest.mark.parametrize("state", [DONE, FAILED, CANCELLED])
def test_move_a_finished_review(client, queue, session, log, state):  # noqa: F811
    review = in_state(queue, state)
    assert result(move(client, review.id)) == error(409, "The review does not wait")
    session.expire_all()
    assert (review.state, review.requested_at, review.requested_by, log()) == (state, None, None, [])


# @scenario review-pages :: Move an unknown review
def test_move_an_unknown_review(client, queue, log):  # noqa: F811
    review = queue.waiting()
    for review_id in (99, 0, 2 ** 31):
        assert result(move(client, review_id)) == error(404, "The review does not exist")
    assert (listed(client), log()) == ([(review.id, "waiting")], [])


def test_move_without_a_session(browser, client, queue):  # noqa: F811
    first, second = queue.waiting(1), queue.waiting(2)
    assert result(move(browser(), second.id)) == error(401, "Sign in first")
    assert listed(client) == [(first.id, "waiting"), (second.id, "waiting")]


# Who asked for a review


def test_the_request_keeps_the_login(client, sign_in, queue, reviewer):  # noqa: F811
    boris = sign_in("boris")
    failed = in_state(queue, FAILED)
    entry = repeat(boris, failed.id).json()
    assert (entry["state"], entry["requested_by"]) == ("waiting", "boris")
    assert ask(client).json()["requested_by"] == "anna"  # the last request counts
    assert entries(client)[entry["id"]]["requested_by"] == "anna"
    assert entries(client)[failed.id]["requested_by"] is None
    reviewer.pull(2, OTHER)
    queue.pull_request(9, OTHER)
    assert ask(boris, 2, OTHER).json()["requested_by"] == "boris"


# Two team leads at the same time


@pytest.mark.parametrize("requested", [True, False])
def test_two_moves_at_the_same_time(client, queue, engine, clock, requested):  # noqa: F811
    other = queue.waiting(1)
    if requested:
        queue.do(changes.request_review, other.pull_request_id, login="boris")
    second, third = queue.waiting(2), queue.waiting(3, OTHER)
    clock.advance(minutes=1)
    ids = second.id, third.id
    moved = together(engine, lambda s: changes.move_to_front(s, ids[0], clock(), login="anna"),
                     lambda s: changes.move_to_front(s, ids[1], clock(), login="boris"))
    assert [review.requested_by for review in moved] == ["anna", "boris"]
    assert moved[1].requested_at < moved[0].requested_at  # the place does not hang on the time of arrival
    assert [id for id, _ in listed(client)] == [third.id, second.id, other.id]


def test_move_while_the_review_starts(client, queue, engine, clock):  # noqa: F811
    review = queue.waiting()
    id = review.id
    started, refused = together(engine, lambda s: dispatch(s, clock(), 1),
                                lambda s: changes.move_to_front(s, id, clock(), login="anna"))
    assert (started, type(refused), str(refused)) == ([id], Refused, "The review does not wait")
    assert listed(client) == [(id, "running")]


def both(clients, action, review):
    review_id = review.id  # read here: the threads must not share the session of the test
    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(lambda client: action(client, review_id), clients))


@pytest.mark.parametrize("known", [True, False])
def test_two_requests_at_the_same_time(client, sign_in, queue, reviewer, session, known):  # noqa: F811
    number = 1 if known else 5
    queue.pull_request(1)
    reviewer.pull(number)
    clients = [client, sign_in("boris")]
    reviewer.hold("select-one")
    with ThreadPoolExecutor(2) as pool:
        answers = [pool.submit(ask, client, number) for client in clients]
        until(lambda: len(reviewer.calls("select")) == 2)
        reviewer.release("select-one")
    answers = [answer.result() for answer in answers]
    assert sorted(answer.status_code for answer in answers) == [200, 202]
    assert len({answer.json()["id"] for answer in answers}) == 1
    assert count_reviews(session) == 1


@pytest.mark.parametrize("state, statuses", [(WAITING, [200, 409]), (RUNNING, [202, 202])])
def test_two_cancels_at_the_same_time(client, sign_in, queue, state, statuses):  # noqa: F811
    review = in_state(queue, state)
    answers = both([client, sign_in("boris")], cancel, review)
    assert sorted(answer.status_code for answer in answers) == statuses


def test_two_repeats_at_the_same_time(client, sign_in, queue, reviewer, session):  # noqa: F811
    failed = in_state(queue, FAILED)
    answers = both([client, sign_in("boris")], repeat, failed)
    assert sorted(answer.status_code for answer in answers) == [200, 202]
    assert count_reviews(session) == 2
