"""The review worker: it runs in the test with short pauses and a steered clock, and the reviewer is a stub."""
import asyncio
import json
import os
from dataclasses import replace
from datetime import timedelta

import pytest
import sqlalchemy as sa
from platform_api.db.models import (
    Attempt,
    CommonSetting,
    LogEntry,
    PullRequest,
    PullRequestState,
    RepositorySetting,
    Review,
    ReviewState,
    WorkerHeartbeat,
)
from platform_api.queue import changes
from platform_api.settings import load_settings
from platform_api.worker.bridge import Bridge, BridgeError
from platform_api.worker.broker import wake_worker
from platform_api.worker.worker import STOPPED
from real_reviewer import REFUSED, real_reviewer, real_settings  # noqa: F401
from worker_support import FAST, alive, failure, queue, reviewer, start_worker, until, worker_settings  # noqa: F401

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
PENDING, ENDED = ("pending", "Review in progress"), ("error", "The review was cancelled")
FINDINGS = [
    {"severity": "critical", "category": "bug", "confidence": 9, "confirmed": True, "title": "Wrong sum",
     "text": "It adds twice.", "file": "app.py", "line": 7},
    {"severity": "minor", "category": "tests", "confidence": 5, "confirmed": False, "title": "No test",
     "text": "Add\0 one.", "file": "test_app.py", "line": 1}]


def finished(review):
    return until(lambda: review.state in (DONE, FAILED, CANCELLED), review)


def failed_attempt(review, times=1):
    until(lambda: review.attempt_count == times and review.state is not RUNNING, review)


def log(session):
    session.commit()
    return [(entry.text, entry.problem) for entry in session.scalars(sa.select(LogEntry).order_by(LogEntry.id))]


# Every review has one state


# @scenario review-queue :: Successful review
def test_a_successful_review(queue, reviewer, start_worker, session, clock):
    reviewer.pull(1, title="A new title", review={"verdict": "not ready", "risk": "high", "findings": FINDINGS})
    reviewer.hold("asked")
    review = queue.waiting()
    assert review.state is WAITING
    start_worker()
    reviewer.wait_for("asked")
    until(lambda: len(review.attempts[0].steps) == 2, review)
    assert (review.state, review.status_pending, review.pull_request.title) == (RUNNING, True, "A new title")
    assert {step.name for step in review.attempts[0].steps} == {"code ready", "reviewer asked"}
    assert reviewer.reviews == []

    clock.advance(minutes=3)
    reviewer.release("asked")
    finished(review)
    assert (review.state, review.error, review.status_pending) == (DONE, None, False)
    assert (review.ready, review.risk, review.summary, review.model) == (False, "high", "A greeting", "opus")
    assert review.url == "https://github.com/acme/shop/pull/1#r1"
    assert review.published_at == clock()  # GitHub said 12:03
    assert review.duration_seconds == 180
    assert [(f.severity, f.category, f.confidence, f.confirmed, f.title, f.text, f.file, f.line)
            for f in review.findings] == [
        ("critical", "bug", 9, True, "Wrong sum", "It adds twice.", "app.py", 7),
        ("minor", "tests", 5, False, "No test", "Add one.", "test_app.py", 1)]
    [attempt] = review.attempts
    assert (attempt.number, attempt.started_at, attempt.finished_at, attempt.error) == (
        1, clock() - timedelta(minutes=3), clock(), None)
    assert {step.name: step.at for step in attempt.steps} == {
        "code ready": attempt.started_at, "reviewer asked": attempt.started_at, "reviewer answered": clock(),
        "published": clock()}
    assert (reviewer.reviews, reviewer.statuses()) == (["a"], [PENDING, ("failure", "The verdict")])
    entry = session.scalar(sa.select(LogEntry).filter_by(text="#1 start"))
    assert (entry.repository.name, entry.pull_request_number, entry.problem) == ("acme/shop", 1, False)


# @scenario review-queue :: Attempt fails and attempts are left
def test_the_first_attempt_fails(queue, reviewer, start_worker, clock, session):
    reviewer.pull(1, failures=[failure("overloaded")])
    review = queue.waiting()
    worker = start_worker()
    failed_attempt(review)
    assert (review.state, review.attempt_count, review.error) == (WAITING, 1, "overloaded")
    assert review.not_before == clock() + timedelta(minutes=5)
    assert [attempt.error for attempt in review.attempts] == ["overloaded"]
    assert reviewer.statuses() == [PENDING]
    assert ("Attempt 1 of the review failed: overloaded", True) in log(session)

    clock.advance(minutes=4, seconds=59)
    worker.tick()
    session.refresh(review)
    assert (review.state, len(reviewer.calls("run"))) == (WAITING, 1)
    clock.advance(seconds=1)
    finished(review)
    assert (review.state, review.attempt_count, review.error, len(review.attempts)) == (DONE, 2, None, 2)
    assert [call["args"] for call in reviewer.calls("run")] == [["run", "1", "--attempt", n] for n in "12"]
    assert [len(attempt.steps) for attempt in review.attempts] == [2, 4]


# @scenario review-queue :: Last attempt fails
# @scenario review-status :: Third attempt fails
def test_the_third_attempt_fails(queue, reviewer, start_worker, clock):
    reviewer.pull(1, failures=[failure("first"), failure("second"), failure("third")])
    review = queue.waiting()
    start_worker()
    for times in (1, 2, 3):
        failed_attempt(review, times)
        clock.advance(minutes=5)
    assert (review.state, review.error, review.status_pending) == (FAILED, "third", False)
    assert [attempt.error for attempt in review.attempts] == ["first", "second", "third"]
    assert reviewer.statuses() == [PENDING, PENDING, PENDING, ("error", "The review failed")]
    assert reviewer.reviews == []


def test_the_third_attempt_ends_without_a_message(queue, reviewer, start_worker, clock):
    """Nobody has set the status `error` then, so the worker does it."""
    reviewer.pull(1, failures=[failure("no memory", "crash")] * 3)
    review = queue.waiting()
    start_worker()
    for times in (1, 2, 3):
        failed_attempt(review, times)
        clock.advance(minutes=5)
    assert (review.state, review.error) == (FAILED, "The reviewer ended without an answer (exit code 9): no memory")
    assert reviewer.statuses()[-1] == ("error", "The review failed")


# @scenario review-queue :: Nothing to review again
def test_only_the_base_branch_was_merged_in(queue, reviewer, start_worker):
    first = queue.waiting()
    start_worker()
    finished(first)
    reviewer.pull(1, head="b", unchanged=True)
    second = queue.commit(first.pull_request, "b")
    finished(second)
    assert (second.state, second.note) == (DONE, "Only the base branch was merged in")
    assert second.url == first.url == "https://github.com/acme/shop/pull/1#r1"
    assert (second.published_at, second.ready, second.head_sha) == (None, None, "b")
    assert reviewer.reviews == ["a"]


# @scenario review-queue :: Requested review after a merge of the base branch
def test_a_requested_review_after_a_merge_of_the_base_branch(queue, reviewer, start_worker):
    first = queue.waiting()
    start_worker()
    finished(first)
    reviewer.pull(1, head="b", unchanged=True)
    assert queue.commit(first.pull_request, "b", selected=False) is None
    second = queue.do(changes.request_review, first.pull_request_id, login="anna").review
    finished(second)
    assert (second.state, second.note, second.url) == (DONE, None, "https://github.com/acme/shop/pull/1#r2")
    assert reviewer.reviews == ["a", "b"]
    assert reviewer.calls("run")[-1]["args"] == ["run", "1", "--attempt", "1", "--asked"]


def test_dry_run_ends_the_review(queue, reviewer, start_worker):
    reviewer.dry_run()
    review = queue.waiting()
    worker = start_worker()
    finished(review)
    assert (review.state, review.note, review.published_at) == (DONE, "Dry run: nothing was sent to GitHub", None)
    assert queue.commit(review.pull_request, "a") is None  # the timer finds it again and again
    worker.tick()
    assert len(reviewer.calls("run")) == 1


# The rules are checked again at the start


# @scenario review-queue :: Pull request became a draft
def test_a_pull_request_became_a_draft(queue, reviewer, start_worker):
    review = queue.waiting()
    reviewer.pull(1, draft=True, skipped=True)
    start_worker()
    finished(review)
    assert (review.state, review.cancel_reason) == (CANCELLED, "A skip rule covers the pull request")
    assert (review.cancelled_by, review.pull_request.draft) == (None, True)
    assert (reviewer.asked, reviewer.reviews, reviewer.statuses()) == ([], [], [])


# @scenario review-queue :: Requested pull request was closed
def test_a_requested_pull_request_was_closed(queue, reviewer, start_worker):
    pull_request = queue.pull_request()
    review = queue.do(changes.request_review, pull_request.id, login="anna").review
    reviewer.pull(1, state="CLOSED", closed_at="2026-01-10T11:00:00Z")
    start_worker()
    finished(review)
    assert (review.state, review.cancel_reason) == (CANCELLED, "The pull request was closed")
    assert (reviewer.asked, reviewer.reviews) == ([], [])
    assert (pull_request.state, pull_request.closed_at.hour) == (PullRequestState.CLOSED, 11)


# @scenario review-queue :: Requested review keeps running
def test_a_skip_rule_does_not_stop_a_requested_review(queue, reviewer, start_worker):
    review = queue.do(changes.request_review, queue.pull_request().id, login="anna").review
    reviewer.pull(1, skipped=True)  # the label `no-review`
    start_worker()
    finished(review)
    assert (review.state, reviewer.reviews) == (DONE, ["a"])


def test_a_commit_that_no_event_reported(queue, reviewer, start_worker):
    """The review of the new commit starts with a full count of attempts."""
    reviewer.pull(1, failures=[failure("overloaded")])
    review = queue.waiting()
    start_worker()
    failed_attempt(review)
    reviewer.pull(1, head="b")
    queue.clock.advance(minutes=5)
    finished(review)
    assert (review.state, review.cancel_reason, review.head_sha) == (CANCELLED, "A newer commit came", "a")
    second = queue.session.scalars(sa.select(Review).order_by(Review.id.desc())).first()
    finished(second)
    assert (second.state, second.head_sha, second.attempt_count) == (DONE, "b", 1)
    until(lambda: reviewer.statuses("a") == [PENDING, ENDED])
    assert reviewer.reviews == ["b"]


# Cancel


@pytest.mark.parametrize("ignores_term", [False, True])
def test_cancel_a_running_review(queue, reviewer, start_worker, ignores_term):
    if ignores_term:
        reviewer.ignores_term()
    reviewer.settings(max_parallel=1)
    reviewer.hold("asked")
    reviewer.pull(2, head="b")
    review, second = queue.waiting(1), queue.commit(queue.pull_request(2, head="b"), "b")
    start_worker()
    reviewer.wait_for("asked")
    until(lambda: review.status_pending, review)
    queue.do(changes.cancel, review.id, login="anna")
    finished(review)
    assert (review.state, review.cancelled_by, review.cancel_reason) == (CANCELLED, "anna", None)
    assert not alive(reviewer.calls("run")[0]["pid"])
    until(lambda: reviewer.statuses() == [PENDING, ENDED])
    until(lambda: not review.status_pending, review)
    until(lambda: second.state is RUNNING, second)
    reviewer.release("asked")
    finished(second)
    assert reviewer.reviews == ["b"]


def test_nobody_can_cancel_after_go(queue, reviewer, start_worker):
    reviewer.hold("published")
    review = queue.waiting()
    start_worker()
    reviewer.wait_for("published")
    with pytest.raises(changes.Refused, match="The review is published already"):
        queue.do(changes.cancel, review.id, login="anna")
    reviewer.release("published")
    finished(review)
    assert review.state is DONE


def test_a_cancel_just_before_the_publishing(queue, reviewer, start_worker):
    """The worker has not looked for a cancel yet, so only the answer to the question of the reviewer stops it."""
    reviewer.hold("asked")
    review = queue.waiting()
    start_worker(pace=replace(FAST, watch=60))
    reviewer.wait_for("asked")
    queue.do(changes.cancel, review.id, login="anna")
    reviewer.release("asked")
    finished(review)
    assert (review.state, review.cancelled_by, reviewer.reviews) == (CANCELLED, "anna", [])


def test_a_reviewer_that_hangs(queue, reviewer, start_worker):
    reviewer.hold("asked")
    review = queue.waiting()
    start_worker(pace=replace(FAST, longest_run=0.5))
    failed_attempt(review)
    assert (review.state, review.error) == (WAITING, "The reviewer gave no answer in 0 minutes")


# @scenario review-queue :: Cancel between two attempts
def test_cancel_between_two_attempts(queue, reviewer, start_worker, worker_settings):
    reviewer.pull(1, failures=[failure("overloaded")])
    review = queue.waiting()
    start_worker(pace=replace(FAST, tick=60))  # only the message wakes the worker
    failed_attempt(review)
    queue.do(changes.cancel, review.id, login="anna")
    wake_worker(worker_settings)
    until(lambda: not review.status_pending, review)
    assert (review.state, reviewer.statuses()) == (CANCELLED, [PENDING, ENDED])


# @scenario review-queue :: Repository turned off between two attempts
def test_a_repository_is_turned_off_between_two_attempts(queue, reviewer, start_worker):
    reviewer.pull(1, failures=[failure("overloaded")])
    review = queue.waiting()
    start_worker()
    failed_attempt(review)
    queue.do(changes.turn_off_repository, review.pull_request.repository_id)
    until(lambda: not review.status_pending, review)
    assert (review.state, review.cancel_reason) == (CANCELLED, "The repository was turned off")
    assert reviewer.statuses() == [PENDING, ENDED]


# @scenario review-queue :: Commit has a final status
def test_a_final_status_stays(queue, reviewer, start_worker):
    reviewer.pull(1, review={"verdict": "not ready"})
    first = queue.waiting()
    worker = start_worker()
    finished(first)
    reviewer.pull(1, failures=[failure("GitHub did not answer", at="start")])  # before the status `pending`
    second = queue.do(changes.repeat_review, first.id, login="anna").review
    failed_attempt(second)
    queue.do(changes.cancel, second.id, login="anna")
    worker.tick()
    until(lambda: second.state is CANCELLED and not second.status_pending, second)
    assert reviewer.statuses() == [PENDING, ("failure", "The verdict")]


def test_the_status_of_a_cancelled_review_is_tried_again(queue, reviewer, start_worker, session, clock):
    """GitHub is down: the loop goes on, the log gets one entry, and later the status is set."""
    reviewer.pull(1, failures=[failure("overloaded")])
    review = queue.waiting()
    worker = start_worker()
    failed_attempt(review)
    reviewer.breaks("status")
    queue.do(changes.cancel, review.id, login="anna")
    until(lambda: reviewer.calls("status"))
    for _ in range(3):
        worker.tick()
        clock.advance(minutes=2)
    reviewer.pull(2, head="b")
    other = queue.commit(queue.pull_request(2, head="b"), "b")
    finished(other)
    text = "The status of the cancelled review of #1 was not set: GitHub did not answer"
    assert [entry for entry in log(session) if "was not set" in entry[0]] == [(text, True)]
    assert len(reviewer.calls("status")) > 1
    reviewer.heals("status")
    clock.advance(hours=1)
    until(lambda: not review.status_pending, review)
    assert reviewer.statuses().count(ENDED) == 1


# After an attempt that published


def test_the_answer_of_github_was_lost(queue, reviewer, start_worker, clock):
    """GitHub took the review, but the attempt failed: the worker asks GitHub before the attempt counts as failed."""
    reviewer.pull(1, failures=[failure("connection reset", at="published")])
    review = queue.waiting()
    start_worker()
    finished(review)
    assert (review.state, review.attempt_count, review.error) == (DONE, 1, None)
    assert (review.url, reviewer.reviews) == ("https://github.com/acme/shop/pull/1#r1", ["a"])
    assert reviewer.statuses()[-1] == ("success", "The verdict")


def test_github_does_not_answer_after_the_last_attempt(queue, reviewer, start_worker, clock, session):
    """The last attempt got `go`: only GitHub knows whether the review is there, so the worker asks until it answers."""
    reviewer.pull(1, failures=[failure("1"), failure("2"), failure("connection reset", at="published")])
    review = queue.waiting()
    worker = start_worker()
    for times in (1, 2):
        failed_attempt(review, times)
        if times == 2:
            reviewer.breaks("recover")
        clock.advance(minutes=5)
    until(lambda: reviewer.calls("recover"))
    worker.tick()
    session.refresh(review)
    assert review.state is RUNNING
    reviewer.heals("recover")
    finished(review)
    assert (review.state, review.attempt_count) == (DONE, 3)


# Secrets


# @scenario review-records :: Token in an error
def test_a_token_in_an_error_is_not_saved(queue, reviewer, start_worker, session, required_environment):
    token, model = "ghs_16C7e42F292c6912E7710c838347Ae178B4a", required_environment["CLAUDE_CODE_OAUTH_TOKEN"]
    reviewer.pull(1, failures=[failure(f"fatal: https://x-access-token:{token}@github.com refused {model}")])
    review = queue.waiting()
    start_worker()
    failed_attempt(review)
    expected = "fatal: https://x-access-token:***@github.com refused ***"
    assert (review.error, review.attempts[0].error) == (expected, expected)
    assert (f"#1 FAILED: {expected}", True) in log(session)
    assert (f"Attempt 1 of the review failed: {expected}", True) in log(session)
    assert not [text for text, _ in log(session) if token in text or model in text]


def test_the_path_of_the_app_key_is_not_saved(queue, reviewer, start_worker, session, worker_settings):
    key = str(worker_settings.github_app_key_file)
    reviewer.breaks("repos", f"openssl -sign {key} failed")
    reviewer.pull(1, failures=[failure(f"Could not open {key}")])
    review = queue.waiting()
    start_worker()
    failed_attempt(review)
    assert (review.error, review.attempts[0].error) == ("Could not open ***", "Could not open ***")
    entry = ("The repositories of the App were not read: openssl -sign *** failed", True)
    until(lambda: entry in log(session))
    assert ("#1 FAILED: Could not open ***", True) in log(session)
    assert not [text for text, _ in log(session) if key in text]


def test_what_the_reviewer_gets(queue, reviewer, start_worker, session, required_environment, tmp_path):
    review = queue.waiting()
    session.add_all([
        CommonSetting(key="language", value="German"),
        RepositorySetting(repository=review.pull_request.repository, key="max_findings", value=5)])
    session.commit()
    start_worker()
    finished(review)
    [call] = reviewer.calls("run")
    assert call["team"] == {"common": {"language": "German"}, "repository": {"max_findings": 5},
                            "since": "2026-01-10T12:00:00Z"}
    environment = call["environment"]
    assert not os.path.exists(environment["PRBOT_TEAM_SETTINGS"])
    assert {name: environment[name] for name in ("PRBOT_REPO", "GITHUB_APP_ID", "CLAUDE_CODE_OAUTH_TOKEN")} == {
        "PRBOT_REPO": "acme/shop", "GITHUB_APP_ID": "12345", "CLAUDE_CODE_OAUTH_TOKEN": "model-token-of-the-test"}
    for name in ("GITHUB_WEBHOOK_SECRET", "POSTGRES_PASSWORD"):
        assert required_environment[name] not in json.dumps(environment)


# @scenario installation :: Model refuses the token
def test_the_model_refuses_the_token(queue, real_reviewer, real_settings, start_worker, reviewer):
    head = real_reviewer.pr.head
    real_reviewer.answers(REFUSED)
    review = queue.commit(queue.pull_request(head=head), head)
    start_worker(real_settings)
    failed_attempt(review)
    assert review.state is WAITING
    assert review.error.startswith("The model refused the sign-in: ")
    assert "Invalid bearer token" in review.error
    assert real_reviewer.pr.reviews == []


# The loop


# @scenario review-queue :: Limit is raised
def test_the_limit_is_raised_while_the_worker_runs(queue, reviewer, start_worker, session):
    reviewer.settings(max_parallel=1)
    reviewer.pull(1, "acme/blog")
    reviewer.hold("asked")
    first, second = queue.waiting(1), queue.waiting(1, "acme/blog")
    worker = start_worker()
    reviewer.wait_for("asked")
    worker.tick()
    session.expire_all()
    assert (first.state, second.state) == (RUNNING, WAITING)
    session.add(CommonSetting(key="max_parallel", value=2))
    session.commit()
    until(lambda: second.state is RUNNING, first, second)
    assert first.state is RUNNING
    reviewer.release("asked")
    finished(first), finished(second)


def test_settings_that_cannot_be_read_do_not_stop_the_loop(queue, reviewer, start_worker, session):
    reviewer.breaks("settings", "config.local.json is not JSON")
    review = queue.waiting()
    worker = start_worker()
    finished(review)  # one at a time
    worker.tick()
    problems = [text for text, problem in log(session) if problem]
    assert problems == ["The settings of the server were not read: config.local.json is not JSON"]


def test_the_queue_goes_on_without_redis(queue, reviewer, start_worker, worker_settings, session):
    """The message is lost, and the rows keep the work."""
    settings = replace(worker_settings, redis_url="unix:///does/not/exist")
    wake_worker(settings)  # a request of a team lead does not fail
    review = queue.waiting()
    worker = start_worker(settings)
    until(lambda: review.state is RUNNING, review)
    worker.tick()
    assert review.claimed_at is None
    worker.stop()
    start_worker()
    queue.clock.advance(seconds=30)
    finished(review)
    assert review.state is DONE


def test_a_second_message_starts_nothing(queue, reviewer, start_worker):
    reviewer.hold("asked")
    review = queue.waiting()
    worker = start_worker()
    reviewer.wait_for("asked")
    for _ in range(2):
        asyncio.run_coroutine_threadsafe(worker.worker.run_review(review.id), worker.loop).result(10)
    reviewer.release("asked")
    finished(review)
    assert (review.state, review.attempt_count, len(reviewer.calls("run"))) == (DONE, 1, 1)


def test_signs_of_life(queue, reviewer, start_worker, clock, session):
    reviewer.hold("asked")
    review = queue.waiting()
    start_worker()
    reviewer.wait_for("asked")
    clock.advance(minutes=10)  # a long review is not an interrupted one
    until(lambda: review.heartbeat_at == clock(), review)
    beat = until(lambda: session.get(WorkerHeartbeat, 1), review)
    assert beat.at == clock()
    reviewer.release("asked")
    finished(review)
    assert (review.state, review.attempt_count) == (DONE, 1)


def test_a_review_without_a_sign_of_life_is_interrupted(queue, reviewer, start_worker, clock):
    worker = start_worker()
    worker.tick()
    reviewer.pull(1)
    pull_request = queue.pull_request()
    review = Review(pull_request=pull_request, head_sha="a", state=RUNNING, queued_at=clock(), claimed_at=clock(),
                    heartbeat_at=clock(), attempt_count=1,
                    attempts=[Attempt(number=1, started_at=clock())])
    queue.session.add(review)
    queue.session.commit()
    clock.advance(minutes=2)
    worker.tick()
    queue.session.refresh(review)
    assert (review.state, review.attempt_count) == (RUNNING, 1)
    clock.advance(seconds=1)
    finished(review)
    assert (review.state, review.attempt_count) == (DONE, 2)


# The stop


# @scenario review-queue :: Restart during a review
def test_a_stop_while_the_reviewer_is_being_started(queue, reviewer, start_worker):
    """asyncio connects the pipes of a new process in a task of its own. When that task is cancelled too, the start of
    the process never ends. A loaded server is slow here, and so is this one."""
    worker = start_worker()
    connect = worker.loop.connect_write_pipe

    async def slow_connect(*args):
        await asyncio.sleep(2)
        return await connect(*args)

    worker.loop.connect_write_pipe = slow_connect
    review = queue.waiting()
    until(lambda: reviewer.calls("run"))  # its process runs, and its pipes are not connected
    worker.stop()
    assert not alive(reviewer.calls("run")[0]["pid"])
    queue.session.refresh(review)
    assert (review.state, review.attempt_count) == (RUNNING, 1)

    reviewer.hold("settings")  # the next attempt waits, so the test can see the state before it
    start_worker()
    until(lambda: review.state is WAITING, review)
    assert (review.attempt_count, [attempt.error for attempt in review.attempts]) == (1, [STOPPED])
    reviewer.release("settings")
    finished(review)
    assert (review.state, review.attempt_count, reviewer.reviews) == (DONE, 2, ["a"])


# The connection to bridge.py


def test_the_helper_for_one_command(reviewer, worker_settings, tmp_path):
    reviewer.repositories("acme/shop")
    bridge = Bridge(worker_settings)
    call = lambda *args, **options: asyncio.run(bridge.call(*args, **options))  # noqa: E731
    assert call("repos")["repositories"] == [{"name": "acme/shop", "skipped": False, "since": None}]
    assert call("select", 1, repository="acme/shop")["pull_requests"][0]["head"] == "a"
    with pytest.raises(BridgeError, match="9 is not a pull request of acme/shop") as error:
        call("select", 9, repository="acme/shop")
    assert error.value.code == "not_found"
    reviewer.hold("settings")
    with pytest.raises(BridgeError, match="gave no answer to `settings` in 0.3 seconds"):
        call("settings", timeout=0.3)
    assert not alive(reviewer.calls("settings")[-1]["pid"])


def test_the_paths_of_the_reviewer_can_be_set(environment, reviewer, tmp_path):
    assert load_settings(environment).reviewer_path.parts[-2:] == ("auto-review", "bridge.py")
    settings = load_settings(environment | {"REVIEWER_PATH": str(reviewer.path), "REVIEWER_DATA": str(tmp_path / "d")})
    asyncio.run(Bridge(settings).call("select", 1, repository="acme/shop"))
    assert reviewer.calls("select")[0]["environment"]["PRBOT_DATA"] == str(tmp_path / "d" / "acme__shop")
