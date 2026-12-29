"""The timer: what it finds, what it leaves alone, and when it runs. The worker runs, and the reviewer is a stub."""
import asyncio
from datetime import datetime, timedelta

import pytest
import sqlalchemy as sa
from github_events import github  # noqa: F401
from platform_api.db.models import GithubEvent, LogEntry, PullRequest, PullRequestState, Repository
from platform_api.queue import changes
from platform_api.worker.commands import new_scheduler
from real_reviewer import answer, real_reviewer, real_settings  # noqa: F401
from test_events import (  # noqa: F401
    CANCELLED,
    DONE,
    RUNNING,
    SHOP,
    WAITING,
    handled,
    log,
    open_pull_requests,
    reviews,
    rows,
    shop,
)
from worker_support import full_server, queue, reviewer, start_worker, until, worker_settings  # noqa: F401

API = "acme/api"


@pytest.fixture
def settings(worker_settings):  # noqa: F811
    """The API uses the stub of the reviewer too."""
    return worker_settings


@pytest.fixture
def pull(session):
    """`pull(1)`: the saved pull request, read again."""
    def pull(number, repository=SHOP):
        session.rollback()
        session.expire_all()
        return session.scalars(sa.select(PullRequest).join(PullRequest.repository)
                               .where(PullRequest.number == number, Repository.name == repository)).one_or_none()
    return pull


# @scenario review-triggers :: Missed event
def test_a_missed_event(shop, full_server, reviews, clock):
    """Pull requests came while the server was off. The start of the worker finds them; the timer finds later ones."""
    reviewer = full_server.reviewer
    full_server.repositories(SHOP)
    reviewer.pull(7, head="c7", title="Seven")
    reviewer.pull(3, head="c3", draft=True, skipped=True)
    full_server.start()
    until(lambda: len(reviews()) == 2)
    assert rows(reviews()) == [(1, "a", WAITING), (7, "c7", WAITING)]
    [one, seven] = reviews()
    assert (one.queued_at, one.not_before, seven.pull_request.title, seven.pull_request.opened_at) == (
        clock(), None, "Seven", clock())

    clock.advance(minutes=15)
    reviewer.pull(5)
    full_server.sweep()
    assert rows(reviews()) == [(1, "a", WAITING), (7, "c7", WAITING), (5, "a", WAITING)]


def test_the_draft_is_known(shop, full_server, pull, reviews):
    full_server.repositories(SHOP)
    full_server.reviewer.pull(1, head="c1", draft=True, skipped=True)
    full_server.start()
    until(lambda: pull(1))
    assert (pull(1).draft, pull(1).head_sha, reviews()) == (True, "c1", [])
    full_server.reviewer.pull(1, head="c2")
    full_server.sweep()
    assert (pull(1).head_sha, reviews()) == ("c2", [])


def test_the_timer_runs_every_15_minutes(settings):
    """The schedules of the scheduler that the command `scheduler` runs."""
    async def schedules():
        found = []
        for source in new_scheduler(settings).sources:
            await source.startup()
            found += await source.get_schedules()
        assert len(found) == 2
        return {task.task_name: task.cron for task in found}

    assert asyncio.run(schedules()) == {"sweep": "*/15 * * * *", "remove_old_events": "0 3 * * *"}


# @scenario review-triggers :: Pull request is already in the queue
def test_a_pull_request_in_the_queue(shop, reviewer, start_worker, reviews, queue):
    first = queue.commit(queue.pull_request(1), "a")
    waiting = queue.commit(queue.pull_request(2), "a")
    reviewer.pull(2)
    reviewer.hold("asked")
    worker = start_worker()
    reviewer.wait_for("asked")
    reviewer.repositories(SHOP)
    worker.wait_for_sweep()
    assert len([call for call in reviewer.calls("select")]) == 1
    assert rows(reviews()) == [(1, "a", RUNNING), (2, "a", WAITING)]
    assert [review.id for review in reviews()] == [first.id, waiting.id]


# @scenario review-triggers :: Missed closing
def test_a_missed_closing(shop, full_server, reviews, pull, client):
    reviewer = full_server.reviewer
    reviewer.pull(2)
    full_server.repositories(SHOP)
    full_server.start()
    until(lambda: len(reviews()) == 2)
    assert open_pull_requests(client) == [1, 2]
    reviewer.pull(1, state="MERGED", merged_at="2026-01-10T12:30:00Z", closed_at="2026-01-10T12:30:01Z")
    full_server.sweep()
    assert (pull(1).state, pull(1).merged_at.isoformat(), pull(1).closed_at.isoformat()) == (
        PullRequestState.MERGED, "2026-01-10T12:30:00+00:00", "2026-01-10T12:30:01+00:00")
    assert rows(reviews()) == [(1, "a", CANCELLED), (2, "a", WAITING)]
    assert reviews()[0].cancel_reason == "The pull request was closed"
    assert open_pull_requests(client) == [2]
    calls = len(reviewer.calls("select"))
    full_server.sweep()
    assert len(reviewer.calls("select")) == calls + 2  # it asks for the closed one only once


def test_a_pull_request_that_github_does_not_know_any_more(shop, full_server, reviews, pull, queue, clock):
    queue.commit(queue.pull_request(8), "a")
    full_server.repositories(SHOP)
    full_server.start()
    until(lambda: len(reviews()) == 2)
    full_server.wait_for_sweep()
    assert (pull(8).state, pull(8).closed_at) == (PullRequestState.CLOSED, clock())
    assert rows(reviews()) == [(8, "a", CANCELLED), (1, "a", WAITING)]


# @scenario review-triggers :: One repository cannot be read
def test_a_repository_that_cannot_be_read(full_server, shop, reviews, session):
    full_server.reviewer.pull(2, repository=API)
    full_server.reviewer.breaks("select", repository=SHOP)
    full_server.repositories(SHOP, API)
    full_server.start()
    full_server.wait_for_sweep()
    assert (rows(reviews(API)), reviews()) == ([(2, "a", WAITING)], [])
    full_server.sweep()  # a repeated problem is no new entry
    problems = session.scalars(sa.select(LogEntry).filter_by(problem=True)).all()
    assert [(entry.text, entry.repository_id) for entry in problems] == [
        ("The pull requests of acme/shop were not read: GitHub did not answer", shop.id)]
    full_server.reviewer.heals("select", SHOP)
    full_server.sweep()
    assert rows(reviews()) == [(1, "a", WAITING)]


# @scenario review-triggers :: Cancelled review is left alone
def test_a_cancelled_review(shop, full_server, reviews, queue):
    full_server.repositories(SHOP)
    full_server.start()
    until(reviews)
    queue.do(changes.cancel, reviews()[0].id, login="anna")
    full_server.sweep()
    assert rows(reviews()) == [(1, "a", CANCELLED)]
    full_server.reviewer.pull(1, head="b")
    full_server.sweep()
    assert rows(reviews()) == [(1, "a", CANCELLED), (1, "b", WAITING)]


def test_the_timer_respects_the_quiet_time(shop, full_server, reviews, clock):
    full_server.set(quiet_minutes=5)
    full_server.repositories(SHOP)
    full_server.reviewer.pull(1, head="b", reviewed="a")
    full_server.start()
    until(reviews)
    assert reviews()[0].not_before == clock() + timedelta(minutes=5)


# The repositories


def test_the_repositories_of_the_app(full_server, shop, session, clock, queue, reviews):
    """New ones come, removed ones go, and an answer that failed changes nothing."""
    waiting = queue.commit(queue.pull_request(1), "a")
    full_server.reviewer.pull(5, repository=API, created_at="2026-01-10T11:00:00Z")
    full_server.reviewer.pull(6, repository=API, created_at="2026-01-10T12:01:00Z")
    full_server.reviewer.breaks("repos")
    full_server.repositories(API)
    full_server.start()
    full_server.wait_for_sweep()
    session.expire_all()
    assert (shop.removed_at, waiting.state) == (None, WAITING)
    assert log(session) == ["The repositories of the App were not read: GitHub did not answer"]

    full_server.reviewer.heals("repos")
    clock.advance(minutes=1)
    full_server.sweep()
    session.expire_all()
    assert (shop.removed_at, waiting.state, waiting.cancel_reason) == (
        clock(), CANCELLED, "The repository was removed")
    api = session.scalars(sa.select(Repository).filter_by(name=API)).one()
    assert (api.is_on, api.installed_at, api.removed_at) == (True, clock(), None)
    assert rows(reviews(API)) == [(6, "a", WAITING)]  # 5 is older than the installation

    clock.advance(minutes=1)
    full_server.repositories(SHOP)
    full_server.sweep()
    session.expire_all()
    assert (shop.installed_at, shop.removed_at, api.removed_at) == (clock(), None, clock())


def test_repositories_that_are_off(full_server, shop, session, queue, reviews, clock):
    waiting = queue.commit(queue.pull_request(1), "a")
    api = Repository(name=API, installed_at=clock(), is_on=False)
    session.add(api)
    session.commit()
    full_server.reviewer.pull(2, repository=API)
    full_server.set(skip_repos=["acme/sh*"])
    full_server.repositories(SHOP, API)
    full_server.start()
    full_server.wait_for_sweep()
    session.expire_all()
    assert (waiting.state, waiting.cancel_reason) == (CANCELLED, "The repository was turned off")
    assert (shop.is_on, shop.removed_at, reviews(API)) == (True, None, [])
    full_server.set()
    full_server.sweep()
    assert rows(reviews()) == [(1, "a", CANCELLED), (1, "a", WAITING)]


# Older answers of GitHub


def test_an_event_during_the_timer(full_server, shop, github, handled, reviews, pull):
    """The timer has an older list: it must not undo what the events brought in the meantime."""
    reviewer = full_server.reviewer
    reviewer.pull(2)
    full_server.repositories(SHOP)
    full_server.start()
    until(lambda: len(reviews()) == 2)
    full_server.wait_for_sweep()
    reviewer.hold("select")
    full_server.running.loop.call_soon_threadsafe(
        lambda: full_server.running.worker.start(full_server.running.worker.sweep.run()))
    reviewer.wait_for("select")  # the list with 1 at "a" and 2 as open is on its way
    reviewer.pull(1, head="b")
    reviewer.pull(2, state="CLOSED", closed_at="2026-01-10T12:30:00Z")
    reviewer.pull(3)
    github.pull_request("synchronize", 1, "b")
    github.pull_request("closed", 2)
    github.pull_request("opened", 3)
    handled()
    expected = [(1, "a", CANCELLED), (2, "a", CANCELLED), (1, "b", WAITING), (3, "a", WAITING)]
    assert sorted(rows(reviews())) == sorted(expected)
    reviewer.release("select")
    full_server.wait_for_sweep()
    assert sorted(rows(reviews())) == sorted(expected)
    assert (pull(1).head_sha, pull(2).state, pull(3).state) == ("b", PullRequestState.CLOSED, PullRequestState.OPEN)


def test_an_installation_during_the_timer(full_server, shop, github, handled, session, clock):
    reviewer = full_server.reviewer
    full_server.repositories(SHOP)
    reviewer.hold("repos")
    full_server.start()
    reviewer.wait_for("repos")  # the list with `acme/shop` and without `acme/api` is on its way
    clock.advance(seconds=1)
    github.installation("deleted", SHOP)
    github.installation("created", API)
    handled()
    reviewer.release("repos")
    full_server.wait_for_sweep()
    session.expire_all()
    api = session.scalars(sa.select(Repository).filter_by(name=API)).one()
    assert (shop.removed_at, api.installed_at, api.removed_at) == (clock(), clock(), None)


def test_two_runs_do_not_overlap(full_server, shop):
    full_server.repositories(SHOP)
    full_server.reviewer.hold("repos")
    full_server.start()
    full_server.reviewer.wait_for("repos")
    full_server.do(full_server.running.worker.sweep.run())
    assert len(full_server.reviewer.calls("repos")) == 1
    full_server.reviewer.release("repos")


# Old events


def test_old_events_are_removed(full_server, session, clock):
    def event(name, received, handled_days_ago):
        handled_at = None if handled_days_ago is None else clock() - timedelta(days=handled_days_ago)
        session.add(GithubEvent(delivery_id=name, name="installation", payload={"action": "suspend"},
                                received_at=clock() - timedelta(days=received), handled_at=handled_at))

    full_server.start()
    event("old", 40, 30.001)
    event("handled late", 40, 29.999)
    event("new", 1, 1)
    session.commit()
    full_server.do(full_server.running.worker.events.remove_old())
    session.rollback()
    assert set(session.scalars(sa.select(GithubEvent.delivery_id))) == {"handled late", "new"}


def test_an_unhandled_event_is_not_removed(full_server, shop, session, clock, github):
    full_server.reviewer.breaks("select", repository=SHOP)
    full_server.start()
    github.pull_request()
    clock.advance(days=60)
    full_server.do(full_server.running.worker.events.remove_old())
    session.rollback()
    assert session.scalars(sa.select(GithubEvent.handled_at)).all() == [None]


# The real reviewer


@pytest.mark.parametrize("installed, count", [("before", 1), ("after", 0)])
def test_the_real_reviewer(real_settings, real_reviewer, start_worker, reviews, session, installed, count):
    """`repos` and `select` of the real bridge.py. The timer finds the pull request, except when it is older than the
    installation."""
    opened = datetime.fromisoformat(real_reviewer.pr.created_at)
    session.add(Repository(name=SHOP, installed_at=opened + timedelta(hours=-1 if installed == "before" else 1)))
    session.commit()
    real_reviewer.answers({"structured_output": answer()})
    worker = start_worker(real_settings)
    worker.wait_for_sweep()
    until(lambda: [review.state for review in reviews()] == [DONE] * count)
    assert len(real_reviewer.pr.reviews) == count
    assert log(session) == []
    session.expire_all()
    pull = session.scalars(sa.select(PullRequest)).one()
    assert (pull.number, pull.head_sha, pull.opened_at) == (1, real_reviewer.pr.head, opened)
