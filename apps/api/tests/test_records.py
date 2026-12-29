"""What a team lead reads about reviews: one review in full, the list, and the open pull requests. Where the way of the
data matters, the worker writes it with the stub of the reviewer; the other tests make their rows with the queue."""
import asyncio
from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa
from platform_api.db.models import Attempt, Finding, PullRequest, Repository, Review, ReviewState
from platform_api.queue import changes
from platform_api.queue.changes import Result
from worker_support import (  # noqa: F401
    failure,
    queue,
    report,
    reviewer,
    start_worker,
    until,
    worker_settings,
)

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
SHOP, OTHER = "acme/shop", "acme/other"
REVIEWS, OPEN, CHOICES = "/api/v1/reviews", "/api/v1/pull-requests", "/api/v1/choices"
NOON = "2026-01-10T12:00:00Z"


@pytest.fixture
def settings(worker_settings):  # noqa: F811
    """The API uses the stub of the reviewer too."""
    return worker_settings


def result(answer):
    return answer.status_code, answer.json()


def error(status, text, field=None):
    return status, {"error": {"text": text, "field": field}}


def read(client, review):
    answer = client.get(f"{REVIEWS}/{review.id}")
    assert answer.status_code == 200, answer.text
    return answer.json()


def listed(client, **query):
    """The list as (the ids, the total)."""
    answer = client.get(REVIEWS, params=query)
    assert answer.status_code == 200, answer.text
    return [review["id"] for review in answer.json()["reviews"]], answer.json()["total"]


def finding(severity, line, confirmed=True):
    return {"severity": severity, "category": "bug", "confidence": 9 if confirmed else 4, "confirmed": confirmed,
            "title": f"Problem {line}", "text": f"Text {line}", "file": "shop.py", "line": line}


def publish(queue, review, ready=True, **values):  # noqa: F811
    """A running review is published now."""
    url = f"https://github.com/acme/shop/pull/{review.pull_request.number}#r{review.id}"
    return queue.finish(review, Result(published_at=queue.clock(), url=url, ready=ready, risk="low", summary="Text",
                                       model="opus", duration_seconds=12.5, **values))


def follow(queue, review, head):  # noqa: F811
    """The next review of the same pull request, for the commit `head`. It runs."""
    following = queue.commit(review.pull_request, head)
    queue.start(following)
    return following


# One review in full


# @scenario review-records :: Finished review
def test_a_finished_review(client, queue, reviewer, start_worker, clock):  # noqa: F811
    findings = [finding("critical", 3), finding("minor", 1), finding("minor", 2)]
    reviewer.pull(1, review={"verdict": "not ready", "risk": "high", "summary": "Three problems",
                             "findings": findings})
    review = queue.waiting()
    clock.advance(minutes=1)
    start_worker()
    until(lambda: review.state is DONE, review)
    started, published = "2026-01-10T12:01:00Z", "2026-01-10T12:03:00Z"  # GitHub tells the time of the review
    assert read(client, review) == {
        "id": review.id, "repository": SHOP, "number": 1, "title": "Change 1", "author": "ben", "commit": "a",
        "url": f"https://github.com/{SHOP}/pull/1#r1", "state": "done", "queued_at": NOON, "published_at": published,
        "finished_at": started, "verdict": "not ready", "risk": "high", "summary": "Three problems",
        "model": "opus", "duration_seconds": 120, "error": None, "note": None, "cancelled_by": None,
        "cancel_reason": None, "tokens": None, "findings": findings,
        "attempts": [{"number": 1, "started_at": started, "finished_at": started, "error": None, "steps": [
            {"name": name, "at": started}
            for name in ("code ready", "reviewer asked", "reviewer answered", "published")]}]}


def test_a_ready_review(client, queue):  # noqa: F811
    answer = read(client, publish(queue, queue.running()))
    assert (answer["verdict"], answer["findings"]) == ("ready", [])


# @scenario review-records :: Finding that was not confirmed
def test_a_finding_that_was_not_confirmed(client, queue, reviewer, start_worker):  # noqa: F811
    findings = [finding("major", 1), finding("major", 2, confirmed=False)]
    reviewer.pull(1, review={"verdict": "not ready", "findings": findings})
    review = queue.waiting()
    start_worker()
    until(lambda: review.state is DONE, review)
    assert [(item["title"], item["confidence"], item["confirmed"]) for item in read(client, review)["findings"]] == [
        ("Problem 1", 9, True), ("Problem 2", 4, False)]


# @scenario review-records :: Failed review
def test_a_failed_review(client, queue):  # noqa: F811
    answer = read(client, queue.fail(queue.running(), times=3))
    assert [(attempt["number"], attempt["started_at"], attempt["error"]) for attempt in answer["attempts"]] == [
        (1, NOON, "error 1"), (2, "2026-01-10T12:05:00Z", "error 2"), (3, "2026-01-10T12:10:00Z", "error 3")]
    assert (answer["state"], answer["error"], answer["finished_at"]) == ("failed", "error 3", "2026-01-10T12:10:00Z")
    assert (answer["verdict"], answer["findings"], answer["risk"], answer["summary"]) == (None, [], None, None)
    assert answer["url"] == f"https://github.com/{SHOP}/pull/1"  # nothing was published: the pull request


# @scenario review-records :: Unknown review
def test_an_unknown_review(client, queue):  # noqa: F811
    queue.waiting()
    for review_id in (99, 0, -1, 2 ** 31, 2 ** 80):
        assert result(client.get(f"{REVIEWS}/{review_id}")) == error(404, "The review does not exist")


def test_the_attempts_before_a_request(client, queue):  # noqa: F811
    review = queue.fail(queue.running(), times=2)
    queue.do(changes.request_review, review.pull_request_id, login="anna")
    queue.start(review)
    answer = read(client, publish(queue, review))
    assert [(attempt["number"], attempt["error"]) for attempt in answer["attempts"]] == [
        (1, "error 1"), (2, "error 2"), (3, None)]
    assert (answer["state"], answer["verdict"], answer["error"]) == ("done", "ready", None)


def test_the_cause_of_a_cancel(client, queue):  # noqa: F811
    by_person, by_system = queue.waiting(1), queue.waiting(2)
    queue.do(changes.cancel, by_person.id, login="boris")
    queue.commit(by_system.pull_request, "b")
    answers = [read(client, review) for review in (by_person, by_system)]
    assert [(answer["state"], answer["cancelled_by"], answer["cancel_reason"]) for answer in answers] == [
        ("cancelled", "boris", None), ("cancelled", None, "A newer commit came")]
    assert [(answer["commit"], answer["attempts"], answer["finished_at"]) for answer in answers] == [
        ("a", [], NOON)] * 2


def test_a_review_that_published_nothing(client, queue):  # noqa: F811
    first = publish(queue, queue.running())
    second = queue.finish(follow(queue, first, "b"), Result(url=first.url, note="Only the base branch was merged in"))
    answer = read(client, second)
    assert (answer["state"], answer["note"], answer["url"]) == ("done", "Only the base branch was merged in", first.url)
    assert (answer["verdict"], answer["published_at"], answer["findings"]) == (None, None, [])


# @scenario review-records :: Token in an error
def test_the_api_gives_the_masked_error(client, queue, reviewer, start_worker):  # noqa: F811
    token = "ghs_16C7e42F292c6912E7710c838347Ae178B4a"
    reviewer.pull(1, failures=[failure(f"fatal: https://x-access-token:{token}@github.com refused")])
    review = queue.waiting()
    start_worker()
    until(lambda: review.error and review.state is WAITING, review)
    answer, expected = read(client, review), "fatal: https://x-access-token:***@github.com refused"
    assert (answer["error"], answer["attempts"][0]["error"]) == (expected, expected)


# @scenario user-access :: Data without a session
@pytest.mark.parametrize("path", [REVIEWS, f"{REVIEWS}/1", OPEN, CHOICES])
def test_the_records_without_a_session(browser, queue, path):  # noqa: F811
    queue.waiting()
    assert result(browser().get(path)) == error(401, "Sign in first")


# The progress


# @scenario review-records :: Running review
def test_a_running_review(client, queue, reviewer, start_worker, clock):  # noqa: F811
    reviewer.hold("asked")
    review = queue.waiting()
    clock.advance(minutes=1)
    start_worker()
    reviewer.wait_for("asked")
    until(lambda: review.attempts and len(review.attempts[0].steps) == 2, review)
    answer = read(client, review)
    assert (answer["state"], answer["queued_at"], answer["finished_at"]) == ("running", NOON, None)
    started = "2026-01-10T12:01:00Z"
    assert answer["attempts"] == [{
        "number": 1, "started_at": started, "finished_at": None, "error": None,
        "steps": [{"name": "code ready", "at": started}, {"name": "reviewer asked", "at": started}]}]
    reviewer.release("asked")
    until(lambda: review.state is DONE, review)


# @scenario review-records :: Second attempt
def test_the_steps_of_a_second_attempt(client, queue, reviewer, start_worker, clock):  # noqa: F811
    reviewer.pull(1, failures=[failure("overloaded")])
    review = queue.waiting()
    start_worker()
    until(lambda: review.error and review.state is WAITING, review)
    clock.advance(minutes=5)
    until(lambda: review.state is DONE, review)
    first, second = read(client, review)["attempts"]
    later = "2026-01-10T12:05:00Z"
    assert (first["number"], first["started_at"], first["error"]) == (1, NOON, "overloaded")
    assert first["steps"] == [{"name": name, "at": NOON} for name in ("code ready", "reviewer asked")]
    assert (second["number"], second["started_at"], second["error"]) == (2, later, None)
    assert second["steps"] == [{"name": name, "at": later} for name in (
        "code ready", "reviewer asked", "reviewer answered", "published")]


# The list


@pytest.fixture
def sixty(session, clock):
    """60 reviews, one a minute: the even numbers of `acme/shop` and the odd ones of `acme/other`. The ids fall, so that
    only the time gives the order. It gives the ids, the newest first."""
    repositories = [Repository(name=name, installed_at=clock()) for name in (SHOP, OTHER)]
    reviews = [Review(
        head_sha="a", state=CANCELLED, queued_at=clock() + timedelta(minutes=number),
        pull_request=PullRequest(repository=repositories[number % 2], number=number + 1, title="Change", author="ben",
                                 head_sha="a", opened_at=clock())) for number in range(60)]
    for review in reversed(reviews):
        session.add(review)
        session.flush()
    session.commit()
    return [review.id for review in reversed(reviews)]


# @scenario review-records :: Second page
def test_the_pages(client, sixty):
    assert listed(client) == (sixty[:50], 60)
    assert listed(client, page=2) == (sixty[50:], 60)
    for page in (3, 2 ** 31, 2 ** 80):
        assert listed(client, page=page) == ([], 60)


def test_reviews_of_the_same_time_have_a_stable_order(client, queue):  # noqa: F811
    ids = [queue.waiting(number).id for number in range(1, 5)]
    assert listed(client) == (ids[::-1], 4)


def test_an_entry_of_the_list(client, queue, session):  # noqa: F811
    done = publish(queue, queue.running(1), ready=False)
    session.add_all(Finding(review_id=done.id, **finding("minor", line, confirmed=line < 3)) for line in (1, 2, 3))
    session.commit()
    waiting = queue.waiting(2, OTHER)
    answer = client.get(REVIEWS)
    assert result(answer) == (200, {"total": 2, "reviews": [
        {"id": waiting.id, "repository": OTHER, "number": 2, "title": "Change 2", "author": "ben", "queued_at": NOON,
         "state": "waiting", "verdict": None, "risk": None, "findings": 0, "tokens": None,
         "url": f"https://github.com/{OTHER}/pull/2"},
        {"id": done.id, "repository": SHOP, "number": 1, "title": "Change 1", "author": "ben", "queued_at": NOON,
         "state": "done", "verdict": "not ready", "risk": "low", "findings": 3, "tokens": None,
         "url": done.url}]})


# @scenario review-records :: Filter by repository
def test_filter_by_repository(client, sixty):
    answer = client.get(REVIEWS, params={"repository": SHOP}).json()
    assert ({review["repository"] for review in answer["reviews"]}, answer["total"]) == ({SHOP}, 30)
    assert [review["id"] for review in answer["reviews"]] == sixty[1::2]


def test_filter_by_author_and_state(client, queue, session):  # noqa: F811
    cancelled = queue.waiting(1)
    queue.do(changes.cancel, cancelled.id, login="boris")
    failed = queue.fail(queue.running(2, OTHER), times=3)
    done = publish(queue, queue.running(3, "acme/tools"))
    failed.pull_request.author = "carl"
    done.pull_request.author = None  # the account was deleted
    session.commit()
    assert listed(client, author="ben") == ([cancelled.id], 1)
    assert listed(client, author="carl") == ([failed.id], 1)
    for review, state in ((cancelled, "cancelled"), (failed, "failed"), (done, "done")):
        assert listed(client, state=state) == ([review.id], 1)
    assert listed(client, state="failed", author="carl", repository=OTHER) == ([failed.id], 1)
    assert listed(client, state="failed", author="ben") == ([], 0)


def test_filter_by_period(client, queue, clock):  # noqa: F811
    ids = []
    for number, time in enumerate(["2026-01-08T23:59:59.999999", "2026-01-09T00:00:00", "2026-01-10T23:59:59.999999",
                                   "2026-01-11T00:00:00"], 1):
        clock.time = datetime.fromisoformat(time).replace(tzinfo=UTC)
        ids.append(queue.waiting(number).id)
    first, second, third, fourth = ids
    assert listed(client, **{"from": "2026-01-09", "to": "2026-01-10"}) == ([third, second], 2)
    assert listed(client, **{"from": "2026-01-11", "to": "2026-01-11"}) == ([fourth], 1)
    assert listed(client, **{"from": "2026-01-10"}) == ([fourth, third], 2)
    assert listed(client, to="2026-01-08") == ([first], 1)
    assert listed(client, **{"from": "0001-01-01", "to": "9999-12-31"}) == (ids[::-1], 4)


# @scenario review-records :: Nothing found
def test_nothing_found(client, sixty):
    for query in ({"repository": "acme/unknown"}, {"author": "nobody"}, {"state": "running"}, {"from": "2027-01-01"}):
        assert result(client.get(REVIEWS, params=query)) == (200, {"total": 0, "reviews": []})


@pytest.mark.parametrize("query, field", [
    ({"page": 0}, "page"), ({"page": -1}, "page"), ({"page": "x"}, "page"), ({"state": "ready"}, "state"),
    ({"from": "yesterday"}, "from"), ({"from": "2026-02-30"}, "from"), ({"to": "5"}, "to"),
    ({"to": "2026-01-10T12:00:00Z"}, "to"), ({"from": "2026-01-11", "to": "2026-01-10"}, "from"),
    ({"repository": "acme/shop\0"}, "repository"), ({"author": "\0"}, "author")])
def test_a_wrong_filter(client, query, field):
    answer = client.get(REVIEWS, params=query)
    assert (answer.status_code, answer.json()["error"]["field"]) == (422, field)


@pytest.mark.parametrize("path", [REVIEWS, OPEN])
def test_the_number_of_queries_does_not_grow(client, queue, reviewer, engine, path):  # noqa: F811
    statements = []
    sa.event.listen(engine, "before_cursor_execute", lambda *args: statements.append(args[2]))

    def count():
        statements.clear()
        assert client.get(path).status_code == 200
        return len(statements)

    publish(queue, queue.running(1))
    before = count()
    for number in range(2, 8):
        publish(queue, queue.running(number, f"acme/tool{number}"))
    assert count() == before


# Tokens


@pytest.fixture
def attempts(session, clock):
    """`attempts(review, 100, None)`: more attempts with these numbers of tokens."""
    def attempts(review, *tokens):
        session.add_all(Attempt(review_id=review.id, number=number, started_at=clock(), tokens=used)
                        for number, used in enumerate(tokens, 10))
        session.commit()
    return attempts


def test_the_tokens_of_a_review_and_of_the_list(client, queue, attempts):  # noqa: F811
    """The sum over all attempts. Unknown is null, and not 0."""
    expected = {}
    for tokens, total in [([100_000, 212_000], 312_000), ([None, 212_000], 212_000), ([None, None], None), ([], None),
                          ([0], 0), ([2_000_000_000] * 2, 4_000_000_000)]:
        review = queue.waiting(len(expected) + 1)
        attempts(review, *tokens)
        expected[review.id] = total
        assert read(client, review)["tokens"] == total
    assert {review["id"]: review["tokens"] for review in client.get(REVIEWS).json()["reviews"]} == expected


def test_the_tokens_that_the_worker_saved(client, queue, reviewer, start_worker, clock):  # noqa: F811
    reviewer.pull(1, reports=[report(tokens=100_000), report(tokens=212_000)], failures=[failure("overloaded")])
    review = queue.waiting()
    start_worker()
    until(lambda: review.error and review.state is WAITING, review)
    assert read(client, review)["tokens"] == 100_000
    clock.advance(minutes=5)
    until(lambda: review.state is DONE, review)
    assert read(client, review)["tokens"] == 312_000


# The choices of the filters


def test_the_choices(client, queue, session):  # noqa: F811
    """Everything that the product knows: also a repository without the App, one that is off, one without a pull
    request, and an author whose pull request was never reviewed. The letter case does not change the order."""
    review = queue.waiting(1)
    removed, off = queue.pull_request(2, "acme/Old"), queue.pull_request(3, "acme/zoo")
    queue.pull_request(4)
    removed.author, off.author = "Carl", None  # the account of the second one was deleted
    session.add(Repository(name="acme/new", installed_at=queue.clock()))
    session.commit()
    queue.do(changes.remove_repository, removed.repository_id)
    queue.do(changes.turn_off_repository, off.repository_id)
    assert review.pull_request.author == "ben"
    assert result(client.get(CHOICES)) == (200, {
        "repositories": ["acme/new", "acme/Old", "acme/shop", "acme/zoo"], "authors": ["ben", "Carl"]})


def test_no_choices(client):
    assert result(client.get(CHOICES)) == (200, {"repositories": [], "authors": []})


# Records are kept


# @scenario review-records :: Old review
def test_an_old_review(sign_in, queue, session, clock, start_worker):  # noqa: F811
    review = publish(queue, queue.running(), ready=False)
    session.add(Finding(review_id=review.id, **finding("major", 1)))
    session.commit()
    clock.advance(days=400)
    worker = start_worker()
    asyncio.run_coroutine_threadsafe(worker.worker.events.remove_old(), worker.loop).result(20)  # the daily cleaning
    client = sign_in("boris")
    answer = read(client, review)
    assert (answer["queued_at"], answer["verdict"], answer["summary"]) == (NOON, "not ready", "Text")
    assert answer["findings"] == [finding("major", 1)]
    assert [attempt["started_at"] for attempt in answer["attempts"]] == [NOON]
    assert listed(client) == ([review.id], 1)


# @scenario review-records :: Removed repository
def test_a_review_of_a_removed_repository(client, queue):  # noqa: F811
    review = publish(queue, queue.running())
    queue.do(changes.remove_repository, review.pull_request.repository_id)
    answer = read(client, review)
    assert (answer["repository"], answer["state"], answer["verdict"]) == (SHOP, "done", "ready")
    assert listed(client, repository=SHOP) == ([review.id], 1)


# Open pull requests


def opened(client):
    """The open pull requests as {number: (state, whether the last commit is reviewed)}."""
    answer = client.get(OPEN)
    assert answer.status_code == 200, answer.text
    return {pull["number"]: (pull["state"], pull["last_commit_reviewed"]) for pull in answer.json()}


# @scenario review-records :: States of open pull requests
def test_the_states_of_open_pull_requests(client, queue):  # noqa: F811
    queue.pull_request(1, draft=True)
    queue.pull_request(2)
    publish(queue, queue.running(3))
    publish(queue, queue.running(4), ready=False)
    assert opened(client) == {
        1: ("draft", False), 2: ("no review yet", False), 3: ("ready", True), 4: ("not ready", True)}


def test_an_entry_of_the_open_pull_requests(client, queue, clock):  # noqa: F811
    review = publish(queue, queue.running(7))
    clock.advance(days=-1)
    queue.pull_request(9, OTHER)  # opened earlier, and saved later
    clock.advance(days=2, seconds=5)
    assert result(client.get(OPEN)) == (200, [
        {"repository": OTHER, "number": 9, "title": "Change 9", "author": "ben",
         "url": f"https://github.com/{OTHER}/pull/9", "opened_at": "2026-01-09T12:00:00Z",
         "age_seconds": 2 * 86400 + 5, "state": "no review yet", "last_commit_reviewed": False, "review_id": None},
        {"repository": SHOP, "number": 7, "title": "Change 7", "author": "ben",
         "url": f"https://github.com/{SHOP}/pull/7", "opened_at": NOON, "age_seconds": 86400 + 5, "state": "ready",
         "last_commit_reviewed": True, "review_id": review.id}])


# @scenario review-records :: Draft with a review
def test_a_draft_with_a_review(client, queue, session):  # noqa: F811
    review = publish(queue, queue.running())
    assert opened(client) == {1: ("ready", True)}
    review.pull_request.draft = True
    session.commit()
    assert opened(client) == {1: ("draft", True)}


# @scenario review-records :: New commit after a review
def test_a_new_commit_after_a_review(client, queue):  # noqa: F811
    review = publish(queue, queue.running())
    queue.commit(review.pull_request, "b")
    assert opened(client) == {1: ("ready", False)}


def test_the_last_published_review_decides(client, queue, clock):  # noqa: F811
    review = publish(queue, queue.running(), ready=False)
    clock.advance(minutes=1)
    following = publish(queue, follow(queue, review, "b"))
    assert opened(client) == {1: ("ready", True)}
    queue.commit(following.pull_request, "a")  # back to the first commit: the state is not the one of this commit
    assert opened(client) == {1: ("ready", False)}


# @scenario review-records :: Failed review after a published one
@pytest.mark.parametrize("end", ["failed", "cancelled"])
def test_a_failed_review_after_a_published_one(client, queue, end):  # noqa: F811
    following = follow(queue, publish(queue, queue.running(), ready=False), "b")
    if end == "failed":
        queue.fail(following, times=3)
    else:
        queue.do(changes.cancel, following.id, login="anna")
        queue.do(changes.finish_cancelled, following.id)
    assert following.state.value == end
    assert opened(client) == {1: ("not ready", False)}


# @scenario review-records :: Only a failed review
def test_only_a_failed_review(client, queue):  # noqa: F811
    queue.fail(queue.running(), times=3)
    assert opened(client) == {1: ("no review yet", False)}


def test_a_merge_of_the_base_branch_counts_as_reviewed(client, queue, clock):  # noqa: F811
    review = publish(queue, queue.running(), ready=False)
    clock.advance(minutes=1)
    following = follow(queue, review, "b")
    assert opened(client) == {1: ("not ready", False)}
    queue.finish(following, Result(url=review.url, note="Only the base branch was merged in"))
    assert opened(client) == {1: ("not ready", True)}


def test_a_dry_run_is_no_review(client, queue):  # noqa: F811
    queue.finish(queue.running(), Result(note="Dry run: nothing was sent to GitHub"))
    assert opened(client) == {1: ("no review yet", False)}


def test_only_open_pull_requests_of_repositories_that_are_on(client, queue, reviewer):  # noqa: F811
    queue.pull_request(1)
    queue.pull_request(2, state="closed")
    queue.pull_request(3, state="merged")
    off, removed = queue.pull_request(4, OTHER), queue.pull_request(5, "acme/removed")
    queue.pull_request(6, "acme/old-shop")
    queue.do(changes.turn_off_repository, off.repository_id)
    queue.do(changes.remove_repository, removed.repository_id)
    assert set(opened(client)) == {1, 6}
    reviewer.settings(skip_repos=["old-*"])
    assert set(opened(client)) == {1}


def test_no_open_pull_requests(client):
    assert result(client.get(OPEN)) == (200, [])


def test_open_pull_requests_while_the_reviewer_does_not_answer(client, queue, reviewer, settings):  # noqa: F811
    queue.pull_request()
    reviewer.breaks("settings", f"{settings.github_app_key_file} failed")
    assert result(client.get(OPEN)) == error(502, "The settings of the server were not read: *** failed")
