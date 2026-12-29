"""Events of GitHub: from the signed request to the queue. The worker runs, and the reviewer is a stub."""
import json
import socket
from dataclasses import replace
from datetime import timedelta

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from github_events import GitHub, github, pull_request_event, signature  # noqa: F401
from platform_api.app import create_app
from platform_api.db.engine import new_engine
from platform_api.db.models import GithubEvent, LogEntry, PullRequest, PullRequestState, Repository, Review, ReviewState
from platform_api.queue import changes
from platform_api.triggers import webhook
from platform_api.triggers.pull_requests import fetch_pull_request
from platform_api.worker.bridge import Bridge, BridgeError
from worker_support import FAST, full_server, queue, reviewer, start_worker, until, worker_settings  # noqa: F401

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
SHOP = "acme/shop"


@pytest.fixture
def settings(worker_settings):  # noqa: F811
    """The API uses the stub of the reviewer too."""
    return worker_settings


@pytest.fixture
def shop(session, clock, queue):
    """The repository `acme/shop`: on, and installed an hour ago."""
    repository = Repository(name=SHOP, installed_at=clock() - timedelta(hours=1))
    session.add(repository)
    session.commit()
    return repository


@pytest.fixture
def handled(session):
    """`handled()`: waits until the worker has handled every event."""
    def handled():
        def look():
            session.rollback()
            return not session.scalar(sa.select(sa.func.count()).where(GithubEvent.handled_at.is_(None)))
        until(look)
        session.expire_all()
    return handled


@pytest.fixture
def reviews(session):
    """`reviews()`: all reviews of `acme/shop`, the oldest first."""
    def reviews(repository=SHOP):
        session.rollback()
        session.expire_all()
        return session.scalars(sa.select(Review).join(Review.pull_request).join(PullRequest.repository)
                               .where(Repository.name == repository).order_by(Review.id)).all()
    return reviews


def rows(reviews):
    return [(review.pull_request.number, review.head_sha, review.state) for review in reviews]


def read(client, path):
    answer = client.get(f"/api/v1/{path}")
    assert answer.status_code == 200, answer.text
    return answer.json()


def open_pull_requests(client, repository=SHOP):
    """The numbers of a repository in the list of open pull requests, sorted."""
    return sorted(pull["number"] for pull in read(client, "pull-requests") if pull["repository"] == repository)


def log(session, problem=True):
    session.rollback()
    return list(session.scalars(sa.select(LogEntry.text).filter_by(problem=problem).order_by(LogEntry.id)))


def events(session):
    session.rollback()
    return session.scalar(sa.select(sa.func.count()).select_from(GithubEvent))


# Only genuine GitHub events are accepted


# @scenario review-triggers :: Correct signature
def test_a_correct_signature(github, session, clock, redis_server):
    answer = github.pull_request(X_GitHub_Delivery="d-1")
    assert (answer.status_code, answer.content) == (202, b"")
    event = session.scalars(sa.select(GithubEvent)).one()  # no worker runs: the answer waits for nothing
    assert (event.delivery_id, event.name, event.received_at, event.handled_at) == (
        "d-1", "pull_request", clock(), None)
    assert event.payload == pull_request_event()
    assert session.scalars(sa.select(Review)).all() == []
    assert json.loads(redis_server.lindex("platform", 0))["task_name"] == "handle_events"


# @scenario review-triggers :: Wrong signature
@pytest.mark.parametrize("wrong", [
    "sha256=" + "0" * 64, "sha1=" + "0" * 40, "sha256=", "å", signature(b"another body", "webhook-secret-of-the-test"),
    signature(json.dumps(pull_request_event()).encode(), "another secret")])
def test_a_wrong_signature(github, shop, full_server, reviews, session, wrong):
    full_server.start()
    body = json.dumps(pull_request_event()).encode()
    answer = github.post("pull_request", body, X_Hub_Signature_256=wrong.encode())
    assert (answer.status_code, answer.json()["error"]["text"]) == (401, "The signature of the event is wrong")
    full_server.do(full_server.running.worker.events.handle())
    assert (events(session), reviews(), full_server.reviewer.calls("select")) == (0, [], [])
    assert log(session) == ["An event of GitHub was refused: the signature is wrong"]


# @scenario review-triggers :: No signature
def test_no_signature(github, session):
    answer = github.post("pull_request", json.dumps(pull_request_event()).encode(), X_Hub_Signature_256=None)
    assert (answer.status_code, answer.json()["error"]["text"]) == (401, "The event has no signature")
    assert events(session) == 0
    assert log(session) == ["An event of GitHub was refused: it has no signature"]


# @scenario review-triggers :: Event of another kind
@pytest.mark.parametrize("name, payload", [
    ("ping", {"zen": "Keep it simple"}), ("push", {"ref": "refs/heads/main", "repository": {"full_name": SHOP}}),
    ("pull_request", pull_request_event("labeled")), ("installation", {"action": "new_permissions_accepted"})])
def test_an_event_of_another_kind(github, shop, full_server, reviews, session, name, payload):
    full_server.start()
    assert github.send(name, payload).status_code == 202
    full_server.do(full_server.running.worker.events.handle())
    assert (events(session), reviews(), full_server.reviewer.calls("select"), log(session)) == (0, [], [], [])


def test_a_flood_of_wrong_requests_does_not_fill_the_log(github, session, clock):
    def flood():
        for _ in range(5):
            assert github.post("push", b"{}", X_Hub_Signature_256="sha256=no").status_code == 401
            assert github.post("push", b"{}", X_Hub_Signature_256=None).status_code == 401

    flood()
    clock.advance(minutes=9, seconds=59)
    flood()
    assert len(log(session)) == 2
    clock.advance(seconds=1)
    flood()
    assert len(log(session)) == 4


@pytest.mark.parametrize("announced", [True, False])
def test_a_body_that_is_too_large(github, session, monkeypatch, announced):
    monkeypatch.setattr(webhook, "LARGEST_BODY", 1000)
    read = []

    def body():
        for _ in range(100):
            read.append(1)
            yield b" " * 500

    fits = b"{}".ljust(1000)
    assert github.post("ping", fits).status_code == 202
    content = b" " * 1001 if announced else body()
    answer = github.client.post("/webhooks/github", content=content, headers={
        "X-GitHub-Event": "ping", "X-GitHub-Delivery": "d", "X-Hub-Signature-256": "sha256=no"})
    assert (answer.status_code, events(session)) == (413, 0)


@pytest.mark.parametrize("name, body, headers", [
    ("pull_request", b"{no json", {}), ("pull_request", b"\xff\xfe", {}), ("pull_request", b"[]", {}),
    ("pull_request", b"[" * 200_000, {}), ("pull_request", b"", {}),
    ("pull_request", b'{"action": "opened"}', {}), ("pull_request", b'{"action": ["opened"]}', {}),
    ("pull_request", b'{"action": "opened", "number": "7", "repository": {"full_name": "acme/shop"}}', {}),
    ("pull_request", json.dumps(pull_request_event() | {"score": float("nan")}).encode(), {}),
    ("installation", b'{"action": "created", "repositories": [7]}', {}),
    ("pull_request", json.dumps(pull_request_event()).encode(), {"X_GitHub_Event": None}),
    ("pull_request", json.dumps(pull_request_event()).encode(), {"X_GitHub_Delivery": None})])
def test_a_signed_request_that_is_not_an_event(github, session, name, body, headers):
    answer = github.post(name, body, **headers)
    assert (answer.status_code, events(session)) == (400, 0)
    assert log(session) == ["An event of GitHub was refused: it is not a valid event"]


# An event puts the pull request into the queue


# @scenario review-triggers :: Opened pull request
def test_an_opened_pull_request(github, shop, full_server, handled, reviews, clock):
    full_server.reviewer.pull(7, title="Add\0 a cart", author="ben", head="c7")
    full_server.start()
    github.pull_request("opened", 7, "c7")
    handled()
    [review] = reviews()
    assert (review.state, review.head_sha, review.queued_at, review.not_before, review.attempt_count) == (
        WAITING, "c7", clock(), None, 0)
    pull = review.pull_request
    assert (pull.number, pull.title, pull.author, pull.head_sha, pull.draft, pull.state, pull.opened_at) == (
        7, "Add a cart", "ben", "c7", False, PullRequestState.OPEN, clock())
    [call] = full_server.reviewer.calls("select")
    assert (call["args"], call["environment"]["PRBOT_REPO"], call["team"]["since"]) == (
        ["select", "7"], SHOP, "2026-01-10T11:00:00Z")


def test_an_event_starts_the_review_at_once(github, shop, reviewer, start_worker, handled, reviews):
    start_worker(pace=replace(FAST, tick=60))
    github.pull_request()
    handled()
    until(lambda: [review.state for review in reviews()] == [DONE])
    assert reviewer.reviews == ["a"]


# @scenario review-triggers :: Skipped pull request in an event
# @scenario review-triggers :: Draft marked as ready in an event
def test_a_draft_that_becomes_ready(github, shop, full_server, handled, reviews, session):
    full_server.reviewer.pull(1, draft=True, skipped=True)
    full_server.start()
    github.pull_request("opened")
    handled()
    assert reviews() == []
    assert session.scalars(sa.select(PullRequest).join(PullRequest.repository).filter_by(name=SHOP)).one().draft is True

    full_server.reviewer.pull(1, draft=False, skipped=False)
    github.pull_request("ready_for_review")
    handled()
    assert rows(reviews()) == [(1, "a", WAITING)]
    assert reviews()[0].pull_request.draft is False


# @scenario review-triggers :: New commit in an event
# @scenario review-triggers :: Second commit in the quiet time
def test_the_quiet_time_starts_again_with_each_commit(github, shop, full_server, handled, reviews, clock):
    full_server.set(quiet_minutes=5)
    full_server.reviewer.pull(1, head="b", reviewed="a")
    full_server.start()
    github.pull_request("synchronize", head="b")
    first = clock()
    handled()
    assert rows(reviews()) == [(1, "b", WAITING)]
    assert reviews()[0].not_before == first + timedelta(minutes=5)

    clock.advance(minutes=3)
    full_server.reviewer.pull(1, head="c")
    github.pull_request("synchronize", head="c")
    handled()
    assert rows(reviews()) == [(1, "b", CANCELLED), (1, "c", WAITING)]
    assert reviews()[0].cancel_reason == "A newer commit came"
    assert reviews()[1].not_before == first + timedelta(minutes=3 + 5)


def test_the_quiet_time_when_the_first_event_is_handled_late(github, shop, full_server, handled, reviews, clock):
    """The first event finds the second commit already, before the event of the second commit comes."""
    full_server.set(quiet_minutes=5)
    full_server.reviewer.pull(1, head="c", reviewed="a")
    full_server.start()
    clock.advance(seconds=10)
    github.pull_request("synchronize", head="b")
    handled()
    clock.advance(seconds=10)
    github.pull_request("synchronize", head="c")
    handled()
    assert rows(reviews()) == [(1, "c", WAITING)]
    assert reviews()[0].not_before == clock() + timedelta(minutes=5)


def test_the_quiet_time_of_a_commit_that_waits_without_one(github, shop, full_server, handled, reviews, queue, clock):
    """The worker itself found the commit at the start of an attempt."""
    full_server.set(quiet_minutes=5)
    full_server.reviewer.pull(1, head="b", reviewed="a")
    queue.commit(queue.pull_request(1), "b")
    full_server.start()
    github.pull_request("synchronize", head="b")
    handled()
    assert reviews()[0].not_before == clock() + timedelta(minutes=5)


def test_the_quiet_time_counts_from_the_event_and_not_from_its_handling(github, shop, full_server, handled, reviews,
                                                                       clock):
    full_server.set(quiet_minutes=5)
    full_server.reviewer.pull(1, head="b", reviewed="a")
    github.pull_request("synchronize", head="b")
    reported = clock()
    clock.advance(minutes=2)
    full_server.start()
    handled()
    assert reviews()[0].not_before == reported + timedelta(minutes=5)


def test_a_commit_during_the_review(github, shop, reviewer, start_worker, handled, reviews, clock):
    reviewer.settings(quiet_minutes=5)
    reviewer.hold("asked")
    start_worker()
    github.pull_request()
    reviewer.wait_for("asked")
    reviewer.pull(1, head="b", reviewed="a")
    github.pull_request("synchronize", head="b")
    handled()
    assert rows(reviews()) == [(1, "a", RUNNING)]
    reviewer.release("asked")
    until(lambda: rows(reviews()) == [(1, "a", DONE), (1, "b", WAITING)])
    assert reviews()[1].not_before == clock() + timedelta(minutes=5)


# @scenario review-triggers :: Repeated delivery
def test_a_repeated_delivery(github, shop, full_server, handled, reviews, session, clock):
    full_server.start()
    github.pull_request(X_GitHub_Delivery="d-1")
    handled()
    clock.advance(minutes=1)
    answer = github.pull_request(X_GitHub_Delivery="d-1")
    full_server.do(full_server.running.worker.events.handle())
    handled()
    assert answer.status_code == 202
    assert rows(reviews()) == [(1, "a", WAITING)]
    assert reviews()[0].queued_at == clock() - timedelta(minutes=1)
    assert (events(session), len(full_server.reviewer.calls("select"))) == (1, 1)


# @scenario review-triggers :: Repository is off
def test_a_repository_that_a_team_lead_turned_off(github, shop, full_server, handled, reviews, session, clock):
    changes.turn_off_repository(session, shop.id, clock())
    session.commit()
    full_server.start()
    assert github.pull_request().status_code == 202
    handled()
    assert reviews() == []


@pytest.mark.parametrize("pattern", ["acme/shop", "acme/s*", "shop"])
def test_a_repository_that_the_server_file_turned_off(github, shop, full_server, handled, reviews, pattern):
    full_server.set(skip_repos=[pattern])
    full_server.start()
    github.pull_request()
    handled()
    assert reviews() == []


def test_an_unknown_repository(github, full_server, handled, reviews, session):
    full_server.start()
    github.pull_request()
    handled()
    assert (reviews(), log(session)) == ([], [])


def test_other_changes_only_save_the_data(github, shop, full_server, handled, reviews, session):
    full_server.start()
    github.pull_request("edited")
    handled()
    assert reviews() == []
    full_server.reviewer.pull(1, title="Better", draft=True)
    github.pull_request("converted_to_draft")
    handled()
    pull = session.scalars(sa.select(PullRequest).filter_by(repository_id=shop.id)).one()
    assert (reviews(), pull.title, pull.draft, pull.head_sha) == ([], "Better", True, "a")


# Events that come late, in a wrong order, or while GitHub does not answer


def test_the_head_of_an_old_event_does_not_replace_a_newer_one(github, shop, full_server, handled, reviews):
    full_server.reviewer.pull(1, head="b")
    full_server.start()
    github.pull_request("synchronize", head="b")
    handled()
    github.pull_request("opened", head="a")
    github.pull_request("closed", head="a")  # it was opened again in the meantime
    handled()
    assert rows(reviews()) == [(1, "b", WAITING)]
    assert reviews()[0].pull_request.head_sha == "b"


def test_an_old_answer_of_github_does_not_replace_a_newer_one(github, shop, full_server, handled, reviews, queue):
    pull = queue.pull_request(head="a")
    full_server.start()
    full_server.reviewer.hold("select-one")
    github.pull_request("edited")
    full_server.reviewer.wait_for("select-one")  # the answer with the commit "a" is on its way
    full_server.reviewer.pull(1, head="b", title="Newer")
    pull.title = "Newer"
    queue.session.commit()
    queue.commit(pull, "b")
    full_server.reviewer.release("select-one")
    handled()
    assert rows(reviews()) == [(1, "b", WAITING)]
    assert (pull.head_sha, pull.title) == ("b", "Newer")
    assert len(full_server.reviewer.calls("select")) == 2


def test_an_event_waits_while_github_does_not_answer(github, shop, full_server, handled, reviews, session, clock):
    reviewer = full_server.reviewer
    session.add(Repository(name="acme/api", installed_at=clock()))
    session.commit()
    reviewer.pull(2, repository="acme/api")
    reviewer.breaks("select", "GitHub said model-token-of-the-test", repository=SHOP)
    full_server.start()
    github.pull_request()
    until(lambda: log(session))
    github.pull_request(number=2, repository="acme/api")
    until(lambda: rows(reviews("acme/api")) == [(2, "a", WAITING)])  # it does not wait for the other one

    calls = lambda: len([call for call in reviewer.calls("select")  # noqa: E731
                         if call["environment"]["PRBOT_REPO"] == SHOP])
    look = lambda: full_server.do(full_server.running.worker.events.handle())  # noqa: E731
    look()
    assert calls() == 1
    clock.advance(seconds=30)
    until(lambda: calls() == 2)
    until(lambda: not full_server.running.worker.events._handling)  # the next pause begins at the end of the call
    clock.advance(seconds=59)
    look()
    assert calls() == 2
    clock.advance(seconds=1)
    until(lambda: calls() == 3)
    assert log(session) == ["The pull request #1 of acme/shop was not read: GitHub said ***"]
    entry = session.scalars(sa.select(LogEntry).filter_by(problem=True)).one()
    assert (entry.repository_id, entry.pull_request_number) == (shop.id, 1)

    reviewer.heals("select", SHOP)
    clock.advance(hours=1)
    handled()
    assert rows(reviews()) == [(1, "a", WAITING)]


def test_the_loop_finds_an_event_without_a_message(github, shop, full_server, handled, reviews, redis_server):
    full_server.start()
    github.client.app.state.settings = replace(
        github.client.app.state.settings, redis_url="unix:///does/not/exist")
    assert github.pull_request().status_code == 202
    handled()
    assert rows(reviews()) == [(1, "a", WAITING)]


# A cancelled commit is left alone


# @scenario pull-request-selection :: Last commit was cancelled
# @scenario pull-request-selection :: New commit after the cancelling
def test_a_cancelled_commit(github, shop, full_server, handled, reviews, queue):
    full_server.start()
    github.pull_request()
    handled()
    queue.do(changes.cancel, reviews()[0].id, login="anna")
    github.pull_request("reopened")
    handled()
    assert rows(reviews()) == [(1, "a", CANCELLED)]
    full_server.reviewer.pull(1, head="b")
    github.pull_request("synchronize", head="b")
    handled()
    assert rows(reviews()) == [(1, "a", CANCELLED), (1, "b", WAITING)]


# A closed pull request leaves the queue


# @scenario review-triggers :: Closed while waiting
# @scenario pull-request-selection :: Reopened pull request
def test_closed_while_waiting_and_reopened(github, shop, full_server, handled, reviews, session):
    reviewer = full_server.reviewer
    full_server.start()
    github.pull_request()
    handled()
    reviewer.pull(1, state="CLOSED", closed_at="2026-01-10T12:30:00Z")
    github.pull_request("closed")
    handled()
    full_server.tick()
    [review] = reviews()
    assert (review.state, review.cancel_reason, review.cancelled_by) == (CANCELLED, "The pull request was closed", None)
    assert (review.pull_request.state, review.pull_request.closed_at.isoformat(), review.pull_request.merged_at) == (
        PullRequestState.CLOSED, "2026-01-10T12:30:00+00:00", None)
    assert [call for call in reviewer.calls("status") if call["environment"]["PRBOT_REPO"] == SHOP] == []
    assert "The review was cancelled: The pull request was closed" in log(session, problem=False)

    reviewer.pull(1, state="OPEN", closed_at=None)
    github.pull_request("reopened")
    handled()
    assert rows(reviews()) == [(1, "a", CANCELLED), (1, "a", WAITING)]
    assert (reviews()[1].pull_request.state, reviews()[1].pull_request.closed_at) == (PullRequestState.OPEN, None)


# @scenario review-triggers :: Closed while running
def test_closed_while_running(github, shop, reviewer, start_worker, handled, reviews, client):
    reviewer.hold("asked")
    start_worker()
    github.pull_request()
    reviewer.wait_for("asked")
    assert open_pull_requests(client) == [1]
    reviewer.pull(1, state="MERGED", merged_at="2026-01-10T12:30:00Z", closed_at="2026-01-10T12:30:00Z")
    github.pull_request("closed")
    handled()
    [review] = reviews()
    assert (review.state, review.cancel_requested_at) == (RUNNING, None)
    assert (review.pull_request.state, review.pull_request.merged_at.isoformat()) == (
        PullRequestState.MERGED, "2026-01-10T12:30:00+00:00")
    assert open_pull_requests(client) == []
    reviewer.release("asked")
    until(lambda: [review.state for review in reviews()] == [DONE])
    assert (reviewer.reviews, reviews()[0].summary) == (["a"], "A greeting")
    assert open_pull_requests(client) == []


# A new repository is known at once


# @scenario review-triggers :: App installed on a repository
@pytest.mark.parametrize("install", [
    lambda github: github.installation("created", SHOP, "acme/api"),
    lambda github: github.installation("unsuspend", SHOP, "acme/api"),
    lambda github: github.installation_repositories(added=[SHOP, "acme/api"])])
def test_the_app_is_installed(github, full_server, handled, reviews, session, clock, client, install):
    full_server.start()
    install(github)
    installed = clock()
    clock.advance(minutes=1)
    full_server.reviewer.pull(4, created_at="2026-01-10T12:01:00Z")
    github.pull_request(number=4)
    handled()
    found = session.scalars(sa.select(Repository).where(Repository.name != full_server.OTHER)
                            .order_by(Repository.name)).all()
    assert [(row.name, row.is_on, row.installed_at, row.removed_at) for row in found] == [
        ("acme/api", True, installed, None), (SHOP, True, installed, None)]
    assert rows(reviews()) == [(4, "a", WAITING)]
    assert [entry for entry in read(client, "repositories") if entry["name"] != full_server.OTHER] == [
        {"name": name, "is_on": True, "turned_off_by": None, "own_rules": 0} for name in ("acme/api", SHOP)]
    assert [(entry["repository"], entry["number"], entry["state"]) for entry in read(client, "queue")] == [
        (full_server.OTHER, 1, "running"), (SHOP, 4, "waiting")]
    entry = session.scalars(sa.select(LogEntry).filter_by(repository_id=found[1].id)).first()
    assert (entry.text, entry.problem) == ("The App was installed on acme/shop", False)


# @scenario review-triggers :: Pull request older than the installation
def test_a_pull_request_older_than_the_installation(github, full_server, handled, reviews, clock):
    full_server.reviewer.pull(1, created_at="2026-01-10T11:59:59Z")
    full_server.start()
    github.installation("created", SHOP)
    github.pull_request("synchronize")
    handled()
    full_server.repositories(SHOP)
    full_server.sweep()
    assert reviews() == []
    assert full_server.reviewer.calls("select")[-1]["team"]["since"] == "2026-01-10T12:00:00Z"


# @scenario review-triggers :: App removed from a repository
@pytest.mark.parametrize("remove", [
    lambda github: github.installation("deleted", SHOP), lambda github: github.installation("suspend", SHOP),
    lambda github: github.installation_repositories(removed=[SHOP])])
def test_the_app_is_removed(github, shop, full_server, handled, reviews, session, queue, clock, client, remove):
    done = Review(pull_request=queue.pull_request(2), head_sha="a", state=DONE, queued_at=clock(),
                  summary="One problem")
    session.add(done)
    session.commit()
    full_server.start()
    github.pull_request()
    handled()
    assert [entry["name"] for entry in read(client, "repositories")] == [full_server.OTHER, SHOP]
    clock.advance(minutes=1)
    remove(github)
    handled()
    session.expire_all()
    assert (shop.removed_at, shop.is_on) == (clock(), True)
    waiting = reviews()[1]
    assert (waiting.state, waiting.cancel_reason) == (CANCELLED, "The repository was removed")
    assert (done.state, done.summary, done.pull_request.repository.name) == (DONE, "One problem", SHOP)
    assert [entry["name"] for entry in read(client, "repositories")] == [full_server.OTHER]
    assert [entry["repository"] for entry in read(client, "queue")] == [full_server.OTHER]
    earlier = read(client, f"reviews/{done.id}")
    assert (earlier["repository"], earlier["state"], earlier["summary"]) == (SHOP, "done", "One problem")
    assert "The App was removed from acme/shop" in log(session, problem=False)
    github.pull_request("synchronize", 1, "b")
    handled()
    assert len(reviews()) == 2


# @scenario review-triggers :: App removed during a review
def test_the_app_is_removed_during_a_review(github, shop, reviewer, start_worker, handled, reviews):
    reviewer.hold("asked")
    start_worker()
    github.pull_request()
    reviewer.wait_for("asked")
    github.installation("deleted", SHOP)
    handled()
    until(lambda: reviews()[0].state is CANCELLED)
    [review] = reviews()
    assert (review.cancel_reason, review.cancelled_by) == ("The repository was removed", None)
    assert (reviewer.reviews, reviewer.calls("status")) == ([], [])


def test_a_second_installation(github, shop, full_server, handled, session, clock):
    """The switch of a team lead stays, and the time of the installation is new."""
    changes.turn_off_repository(session, shop.id, clock())
    session.commit()
    full_server.start()
    clock.advance(minutes=1)
    github.installation("deleted", SHOP)
    clock.advance(minutes=1)
    github.installation("created", SHOP)
    handled()
    session.expire_all()
    assert (shop.is_on, shop.installed_at, shop.removed_at) == (False, clock(), None)


def test_an_installation_without_a_list_of_repositories(github, full_server, handled, session):
    full_server.repositories()
    full_server.start()
    full_server.wait_for_sweep()
    full_server.repositories(SHOP)
    github.send("installation", {"action": "created", "installation": {"id": 5}})
    handled()

    def names():
        session.rollback()
        return set(session.scalars(sa.select(Repository.name).filter_by(removed_at=None)))
    until(lambda: names() == {SHOP, full_server.OTHER})


# An event is not lost in silence


@pytest.fixture
def database_with_switch(engine, tmp_path):
    """The address of the database through a folder of the test. `on()` puts the socket there, `off()` removes it."""
    class Database:
        folder = tmp_path / "pg"
        url = engine.url.update_query_dict({"host": str(folder)})
        socket = folder / ".s.PGSQL.5432"

        def on(self):
            [real] = [path for path in type(tmp_path)(engine.url.query["host"]).glob(".s.PGSQL.*")
                      if not path.name.endswith(".lock")]
            self.socket.symlink_to(real)

        def off(self):
            self.socket.unlink()

    Database.folder.mkdir()
    return Database()


# @scenario installation :: Event while the database is off
def test_an_event_while_the_database_is_off(settings, database_with_switch, engine, shop, full_server, reviews, clock,
                                            session):
    switched = new_engine(database_with_switch.url)
    app = create_app(settings, switched, clock)
    client = TestClient(app, base_url=settings.public_url)
    github = GitHub(client, settings.github_webhook_secret)
    body = json.dumps(pull_request_event()).encode()
    answer = github.post("pull_request", body, X_GitHub_Delivery="d-1")
    assert (answer.status_code, answer.json()["error"]["text"]) == (503, "The event was not saved")
    assert (events(session), reviews()) == (0, [])

    # The database works again. Nobody sends the event once more: the timer brings the review.
    database_with_switch.on()
    full_server.start()
    clock.advance(minutes=15)
    full_server.repositories(SHOP)
    full_server.sweep()
    assert rows(reviews()) == [(1, "a", WAITING)]

    assert github.post("pull_request", body, X_GitHub_Delivery="d-1").status_code == 202  # sent again by hand
    assert events(session) == 1
    switched.dispose()


def test_a_database_that_takes_the_connection_and_says_nothing(settings, database_with_switch, clock, monkeypatch):
    monkeypatch.setattr(webhook, "LONGEST_SAVING", 0.3)
    silent = socket.socket(socket.AF_UNIX)
    silent.bind(str(database_with_switch.socket))
    silent.listen()
    engine = new_engine(database_with_switch.url)
    client = TestClient(create_app(settings, engine, clock), base_url=settings.public_url)
    github = GitHub(client, settings.github_webhook_secret)
    assert github.post("pull_request", json.dumps(pull_request_event()).encode()).status_code == 503
    assert github.post("pull_request", b"{}", X_Hub_Signature_256="sha256=no").status_code == 401
    silent.close()
    engine.dispose()


# A route that needs one pull request


def test_a_route_fetches_a_pull_request(shop, reviewer, worker_settings, engine, clock, session, reviews):
    reviewer.pull(3, draft=True, skipped=True, head="c3")
    reviewer.pull(4, state="CLOSED", closed_at="2026-01-10T12:30:00Z")
    fetch = lambda number: fetch_pull_request(  # noqa: E731
        engine, Bridge(worker_settings), clock, shop.id, number)
    pull = session.get_one(PullRequest, fetch(3))
    assert (pull.number, pull.head_sha, pull.draft, pull.state) == (3, "c3", True, PullRequestState.OPEN)
    assert fetch(3) == pull.id
    assert session.get_one(PullRequest, fetch(4)).state is PullRequestState.CLOSED
    with pytest.raises(BridgeError, match="9 is not a pull request") as error:
        fetch(9)
    assert error.value.code == "not_found"
    assert reviews() == []
