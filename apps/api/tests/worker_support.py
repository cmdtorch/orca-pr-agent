"""Support of the tests that need a worker: a stub of the reviewer, and the worker in a thread of the test.

    def test_x(reviewer, start_worker, queue):
        reviewer.pull(1, failures=[failure("overloaded")])
        review = queue.waiting(1)
        start_worker()
        until(lambda: review.error)      # `until` reads the rows again before each look
"""
import asyncio
import json
import os
import shutil
import threading
import time
from contextlib import suppress
from pathlib import Path

import pytest
from platform_api.settings import load_settings
from platform_api.worker.commands import new_worker
from platform_api.worker.worker import Pace
from sqlalchemy import inspect
from test_queue import Queue

REPOSITORY = "acme/shop"
FAST = Pace(tick=0.1, beat=0.1, watch=0.05, kill_after=0.5, database_pause=0.05)


def until(condition, *rows, seconds=20):
    """Waits until `condition()` is true and gives its value. Before each look it reads `rows` again."""
    end = time.monotonic() + seconds
    while True:
        for row in rows:
            session = inspect(row).session
            session.rollback()
            session.expire_all()
        if value := condition():
            return value
        assert time.monotonic() < end, "it did not happen in time"
        time.sleep(0.02)


def alive(pid):
    try:
        return "Z" not in Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except FileNotFoundError:
        return False


def failure(text, code="failed", at="asked"):
    """A failure of one attempt. `at`: "start" (before the status `pending`), "asked", or "published" (GitHub took the
    review, but the reviewer did not see it). The code "crash" ends the process without a message."""
    return {"code": code, "text": text, "at": at}


class Reviewer:
    """The stub of bridge.py with its GitHub: `folder` holds its files."""

    def __init__(self, folder):
        self.folder = folder
        folder.mkdir()
        self.path = folder / "bridge.py"
        shutil.copy(Path(__file__).parent / "stub_bridge.py", self.path)

    def pull(self, number=1, repository=REPOSITORY, **changes):
        """Sets a pull request on GitHub. A change of a known one keeps its other values. Besides the fields of PULL:
        `failures`: [failure(...)] for the next attempts; `unchanged`: only the base branch was merged in; `review`:
        changes of the result."""
        path = self.folder / "pulls" / repository.replace("/", "__") / f"{number}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        pull = json.loads(path.read_text()) if path.exists() else {
            "number": number, "title": f"Change {number}", "author": "ben", "head": "a", "draft": False,
            "state": "OPEN", "url": f"https://github.com/{repository}/pull/{number}",
            "created_at": "2026-01-10T12:00:00Z", "merged_at": None, "closed_at": None, "reviewed": None,
            "skipped": False, "selected": True, "failures": [], "unchanged": False, "review": {}}
        path.write_text(json.dumps(pull | changes))

    def settings(self, **values):
        """Values of the server files, for example `max_parallel=1`. The values of the team leads are stronger."""
        (self.folder / "settings.json").write_text(json.dumps(values))

    def repositories(self, *names):
        (self.folder / "repositories.json").write_text(json.dumps(
            [{"name": name, "skipped": False, "since": None} for name in names]))

    def breaks(self, command, text="GitHub did not answer", repository=None):
        """From now on every call of this command fails, or only for one repository, until `heals(command)`."""
        self._broken(command, repository).write_text(text)

    def heals(self, command, repository=None):
        self._broken(command, repository).unlink()

    def _broken(self, command, repository):
        return self.folder / ("broken-" + command + (f"-{repository.replace('/', '__')}" if repository else ""))

    def dry_run(self):
        (self.folder / "dry-run").write_text("true")

    def ignores_term(self):
        (self.folder / "ignores-term").touch()

    def hold(self, place):
        """The reviewer waits at "start", "asked", "published" (GitHub has just taken the review), "settings",
        "repos", "select" or "select-one". The last three hold an answer that GitHub has given already."""
        (self.folder / f"hold-{place}").touch()

    def wait_for(self, place):
        until((self.folder / f"reached-{place}").exists)

    def release(self, place):
        (self.folder / f"hold-{place}").unlink()
        (self.folder / f"reached-{place}").unlink(missing_ok=True)

    def _lines(self, name):
        path = self.folder / f"{name}.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def calls(self, command):
        """The calls of a command: {"args", "environment", "team": the settings of the team leads, "pid"}."""
        return [call for call in self._lines("calls") if call["args"][0] == command]

    @property
    def asked(self):
        """The pull requests for which the model was asked: [[repository, number]]."""
        return self._lines("asked")

    @property
    def reviews(self):
        """The commits of all reviews on GitHub."""
        return [review["head"] for _, _, review in self._lines("reviews")]

    def set_status(self, head, state, text):
        with (self.folder / "statuses.jsonl").open("a") as file:
            file.write(json.dumps([head, state, text]) + "\n")

    def statuses(self, head="a"):
        """All statuses of the bot on a commit, the oldest first: [(state, text)]."""
        return [(state, text) for sha, state, text in self._lines("statuses") if sha == head]

    def end(self):
        """Ends what a killed worker left."""
        for call in self._lines("calls"):
            if alive(call["pid"]):
                with suppress(ProcessLookupError):
                    os.kill(call["pid"], 9)


class RunningWorker:
    """The worker in a thread, with the clock of the test."""

    def __init__(self, settings, engine, clock, pace):
        self.settings, self.ready, self.error, self.sweeps = settings, threading.Event(), None, 0
        self.thread = threading.Thread(target=lambda: asyncio.run(self._run(settings, engine, clock, pace)),
                                       daemon=True)  # a worker that does not end fails the test and lets pytest end
        self.thread.start()
        assert self.ready.wait(10)

    async def _run(self, settings, engine, clock, pace):
        self.worker, self.loop = new_worker(settings, engine, clock, pace), asyncio.get_running_loop()
        sweep = self.worker.sweep.run

        async def counted():
            await sweep()
            self.sweeps += 1

        self.worker.sweep.run = counted
        self.task = asyncio.ensure_future(self.worker.run())
        self.ready.set()
        try:
            await self.task
        except asyncio.CancelledError:
            pass
        except BaseException as error:
            self.error = error

    def tick(self):
        """One pass of the loop, up to its end."""
        asyncio.run_coroutine_threadsafe(self.worker.tick(), self.loop).result(20)

    def wait_for_sweep(self):
        """Waits for the end of the sweep that the start of the worker began, and of any other one that runs."""
        until(lambda: self.sweeps and not self.worker.sweep.running)

    def stop(self):
        if self.thread.is_alive():
            self.loop.call_soon_threadsafe(self.task.cancel)
        self.thread.join(20)
        assert not self.thread.is_alive() and self.error is None, self.error


@pytest.fixture
def queue(session, clock):
    """Puts reviews into the queue: see `test_queue.Queue`."""
    return Queue(session, clock)


@pytest.fixture
def reviewer(tmp_path):
    """The stub of the reviewer, with the open pull request 1 of `acme/shop` at the commit "a"."""
    reviewer = Reviewer(tmp_path / "reviewer")
    reviewer.pull(1)
    yield reviewer
    reviewer.end()


@pytest.fixture
def worker_settings(environment, reviewer):
    """The settings of a server that uses the stub of the reviewer."""
    return load_settings(environment | {"REVIEWER_PATH": str(reviewer.path)})


@pytest.fixture
def start_worker(worker_settings, engine, clock):
    """`start_worker()`: starts the worker with short pauses; the end of the test stops it."""
    started = []

    def start(settings=worker_settings, pace=FAST):
        started.append(RunningWorker(settings, engine, clock, pace))
        return started[-1]

    yield start
    for worker in started:
        worker.stop()


class FullServer:
    """A worker whose only place is taken by a review of `acme/other` that does not end. So every other review stays
    `waiting`, and the test can look at the queue."""

    OTHER = "acme/other"

    def __init__(self, reviewer, queue, start_worker):
        self.reviewer, self.start_worker = reviewer, start_worker
        reviewer.settings(max_parallel=1)
        reviewer.pull(1, repository=self.OTHER)
        reviewer.hold("asked")
        self.place = queue.waiting(1, self.OTHER)

    def start(self):
        self.running = self.start_worker()
        self.reviewer.wait_for("asked")
        return self

    def set(self, **values):
        self.reviewer.settings(max_parallel=1, **values)

    def repositories(self, *names):
        """The repositories of the App, `acme/other` included. Before that GitHub does not answer the sweep."""
        self.reviewer.repositories(self.OTHER, *names)

    def do(self, work):
        """Runs a coroutine of the worker to its end."""
        return asyncio.run_coroutine_threadsafe(work, self.running.loop).result(30)

    def sweep(self):
        """One more run of the timer."""
        self.wait_for_sweep()
        self.do(self.running.worker.sweep.run())

    def wait_for_sweep(self):
        self.running.wait_for_sweep()

    def tick(self):
        self.running.tick()


@pytest.fixture
def full_server(reviewer, queue, start_worker):
    return FullServer(reviewer, queue, start_worker)
