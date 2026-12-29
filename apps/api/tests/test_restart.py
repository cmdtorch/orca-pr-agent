"""The worker as a real process that is killed and started again: `python -m platform_api worker`. The scheduler as a
real process too."""
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest
import sqlalchemy as sa
from platform_api.db.models import Review, ReviewState
from platform_api.queue import changes
from real_reviewer import answer, finding, real_reviewer  # noqa: F401
from worker_support import alive, queue, reviewer, until, worker_settings  # noqa: F401

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
STOPPED = "The server stopped during the review"
SCHEDULER_THAT_IS_DUE = """
import sys
from platform_api.__main__ import main
from platform_api.worker.tasks import TASKS
for _, labels in TASKS.values():
    for schedule in labels.get("schedule", []):
        schedule["cron"] = "* * * * *"
sys.argv[1:] = ["scheduler"]
main()
"""


class Process:
    def __init__(self, environment):
        self.process = subprocess.Popen([sys.executable, "-m", "platform_api", "worker"], env=environment,
                                        start_new_session=True)

    @property
    def reviewers(self):
        """The processes of the reviewer that this worker has started."""
        return [int(pid) for task in Path(f"/proc/{self.process.pid}/task").iterdir()
                for pid in (task / "children").read_text().split()]

    def kill(self):
        """As when the server machine stops: nothing can clean up, and the reviewer ends as well."""
        reviewers = self.reviewers if self.process.poll() is None else []
        self.process.kill()
        self.process.wait()
        for pid in reviewers:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


@pytest.fixture
def start(environment, tmp_path):
    """`start(reviewer_environment)`: starts the worker as a process."""
    started = []

    def start(more):
        started.append(Process({"PATH": os.environ["PATH"], "TMPDIR": str(tmp_path)} | environment | more))
        return started[-1]

    yield start
    for process in started:
        process.kill()


@pytest.fixture
def with_stub(reviewer):
    return {"REVIEWER_PATH": str(reviewer.path)}


def running(queue, reviewer_head, attempts):
    """A review that waits for its attempt number `attempts`."""
    review = queue.commit(queue.pull_request(head=reviewer_head), reviewer_head)
    if attempts > 1:
        queue.start(review)
        queue.fail(review, attempts - 1)
        queue.clock.advance(minutes=5)
    return review


# @scenario review-queue :: Restart with waiting reviews
def test_restart_with_waiting_reviews(queue, reviewer, start, with_stub, session):
    reviewer.settings(max_parallel=1)
    for number in (5, 7, 3):
        reviewer.pull(number)
    reviewer.hold("asked")
    first = queue.waiting(5)
    second, third = queue.waiting(7), queue.waiting(3)
    worker = start(with_stub)
    reviewer.wait_for("asked")
    worker.kill()
    session.expire_all()
    assert (second.state, third.state) == (WAITING, WAITING)
    reviewer.release("asked")
    start(with_stub)
    until(lambda: {review.state for review in (first, second, third)} == {DONE}, first, second, third)
    assert [number for _, number in reviewer.asked] == [5, 5, 7, 3]
    assert (second.attempt_count, third.attempt_count) == (1, 1)


# @scenario review-queue :: Restart during a review
def test_restart_during_a_review(queue, real_reviewer, start, session):
    head = real_reviewer.pr.head
    review = running(queue, head, 1)
    worker = start(real_reviewer.environment)
    until(real_reviewer.pid.exists)
    until(lambda: review.status_pending, review)
    worker.kill()

    # The settings of the server cannot be read for a moment, so the test can see the review wait.
    gate = real_reviewer.folder / "auto-review" / "bridge.py"
    program = gate.read_text()
    gate.write_text(f"import os, sys, time\nwhile 'settings' in sys.argv and os.path.exists({str(gate)!r} + '.hold'):\n"
                    f"    time.sleep(0.01)\n{program.replace('#!/usr/bin/python3', '')}")
    hold = Path(f"{gate}.hold")
    hold.touch()
    start(real_reviewer.environment)
    until(lambda: review.state is WAITING, review)
    assert (review.attempt_count, review.error, review.requested_at) == (1, STOPPED, None)
    assert [attempt.error for attempt in review.attempts] == [STOPPED]
    assert real_reviewer.pr.reviews == []
    real_reviewer.answers({"structured_output": answer(ready=False, comments=[finding("major")])})
    hold.unlink()
    until(lambda: review.state is DONE, review)
    assert (review.attempt_count, len(real_reviewer.pr.reviews)) == (2, 1)
    assert review.url == real_reviewer.pr.reviews[0]["html_url"]
    assert [item.title for item in review.findings] == ["Wrong greeting"]


# @scenario review-queue :: Restart during the last attempt
def test_restart_during_the_last_attempt(queue, real_reviewer, start):
    review = running(queue, real_reviewer.pr.head, 3)
    worker = start(real_reviewer.environment)
    until(real_reviewer.pid.exists)
    until(lambda: review.status_pending, review)
    assert real_reviewer.statuses == [("pending", "Review in progress")]
    worker.kill()
    start(real_reviewer.environment)
    until(lambda: review.state is FAILED, review)
    assert (review.error, review.attempts[-1].error, review.attempt_count) == (STOPPED, STOPPED, 3)
    assert real_reviewer.statuses == [("pending", "Review in progress"), ("error", "The review failed")]
    assert real_reviewer.pr.reviews == []


# @scenario review-queue :: Restart right after publishing
def test_restart_right_after_publishing(queue, real_reviewer, start):
    review = running(queue, real_reviewer.pr.head, 3)
    real_reviewer.answers({"structured_output": answer(ready=False, comments=[finding("major")])})
    worker = start(real_reviewer.environment)
    real_reviewer.after_publishing = worker.kill  # GitHub took the review, and nobody hears its answer
    until(lambda: worker.process.poll() is not None)
    queue.session.refresh(review)
    assert (review.state, review.attempt_count) == (RUNNING, 3)
    assert real_reviewer.statuses == [("pending", "Review in progress")]
    real_reviewer.after_publishing = None
    start(real_reviewer.environment)
    until(lambda: review.state is DONE, review)
    [published] = real_reviewer.pr.reviews
    assert (review.url, review.ready, review.error) == (published["html_url"], False, None)
    assert [item.title for item in review.findings] == ["Wrong greeting"]
    assert real_reviewer.statuses[-1] == ("failure", "Not ready: 1 major")


def test_a_cancel_is_finished_after_a_restart(queue, reviewer, start, with_stub):
    reviewer.hold("asked")
    review = queue.waiting()
    worker = start(with_stub)
    reviewer.wait_for("asked")
    until(lambda: review.status_pending, review)
    worker.kill()
    queue.do(changes.cancel, review.id, login="anna")
    start(with_stub)
    until(lambda: review.state is CANCELLED and not review.status_pending, review)
    assert reviewer.statuses() == [("pending", "Review in progress"), ("error", "The review was cancelled")]
    assert (review.cancelled_by, reviewer.reviews) == ("anna", [])


def test_the_reviewer_ends_with_the_worker(queue, reviewer, start, with_stub, session):
    """`docker stop` sends TERM. The review stays as it is, and the next start finds it."""
    reviewer.hold("asked")
    review = queue.waiting()
    worker = start(with_stub)
    reviewer.wait_for("asked")
    worker.process.terminate()
    assert worker.process.wait(20) == 0
    until(lambda: not alive(reviewer.calls("run")[0]["pid"]))
    session.refresh(review)
    assert (review.state, review.attempt_count) == (RUNNING, 1)


def test_the_scheduler_starts_and_stops(environment, session):
    process = subprocess.Popen([sys.executable, "-m", "platform_api", "scheduler"],
                               env={"PATH": os.environ["PATH"]} | environment, stderr=subprocess.PIPE, text=True)
    try:
        for line in process.stderr:
            if "The scheduler is running" in line:
                break
        else:
            pytest.fail("it did not start")
        process.terminate()
        assert process.wait(20) == 0
    finally:
        process.kill()
        process.communicate()
    assert session.scalars(sa.select(Review)).all() == []


def test_the_scheduler_sends_the_tasks_with_a_schedule(environment, redis_server):
    """The command `scheduler`, with each schedule due in every minute, so the first look of the scheduler sends it.
    `test_the_timer_runs_every_15_minutes` checks the real times."""
    def sent():
        return {(message["task_name"], *message["args"])
                for message in map(json.loads, redis_server.lrange("platform", 0, -1))}

    process = subprocess.Popen([sys.executable, "-c", SCHEDULER_THAT_IS_DUE],
                               env={"PATH": os.environ["PATH"]} | environment)
    try:
        until(lambda: len(sent()) >= 2 or process.poll() is not None)
        assert sent() == {("sweep",), ("remove_old_events",)}
    finally:
        process.kill()
        process.wait()
