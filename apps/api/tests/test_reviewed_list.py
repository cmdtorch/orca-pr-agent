"""The list of the pull requests with a review, as a team lead reads it, and the history in the answer of one review.
The tests write the rows themselves, so that each one says exactly which reviews exist."""
from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa
from platform_api.db.models import Attempt, Finding, PullRequest, Repository, Review, ReviewState

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
SHOP, OTHER = "acme/shop", "acme/other"
REVIEWS = "/api/v1/reviews"
MERGED_IN = {"note": "Only the base branch was merged in", "url": "https://github.com/acme/shop/pull/1#review-1"}
DRY_RUN = "Dry run: nothing was sent to GitHub"  # without a `url`


class Rows:
    """Writes pull requests and their reviews. Each review comes into the queue a minute after the one before."""

    def __init__(self, session, clock):
        self.session, self.clock, self.repositories = session, clock, {}

    def pull(self, number=1, repository=SHOP, title="Change", author="ben"):
        if repository not in self.repositories:
            self.repositories[repository] = Repository(name=repository, installed_at=self.clock())
        pull = PullRequest(repository=self.repositories[repository], number=number, title=title, author=author,
                           head_sha="a", opened_at=self.clock())
        self.session.add(pull)
        self.session.commit()
        return pull

    def review(self, pull, findings=None, tokens=(), state=DONE, risk="high", at=None, commit="a", note=None,
               url=None):
        """With a number of `findings` it has a verdict: "ready" without one, else "not ready". `tokens`: one number for
        each attempt."""
        self.clock.advance(minutes=1)
        judged = findings is not None
        review = Review(pull_request=pull, head_sha=commit, state=state, queued_at=at or self.clock(), note=note,
                        url=url, ready=findings == 0 if judged else None,
                        risk=risk if judged else None)
        self.session.add(review)
        self.session.flush()
        self.session.add_all(Finding(review_id=review.id, severity="minor", category="bug", confidence=9,
                                     confirmed=True, title="Problem", text="Text", file="shop.py", line=line)
                             for line in range(findings or 0))
        self.session.add_all(Attempt(review_id=review.id, number=number, started_at=self.clock(), tokens=used)
                             for number, used in enumerate(tokens, 1))
        self.session.commit()
        return review


@pytest.fixture
def rows(session, clock):
    return Rows(session, clock)


def read(client, **query):
    answer = client.get(REVIEWS, params=query)
    assert answer.status_code == 200, answer.text
    return answer.json()


def only_entry(client):
    answer = read(client)
    assert (answer["total"], len(answer["pull_requests"])) == (1, 1)
    return answer["pull_requests"][0]


def ids(client, **query):
    """The list as (the ids of the last reviews, the total)."""
    answer = read(client, **query)
    return [entry["review_id"] for entry in answer["pull_requests"]], answer["total"]


def numbers(client, **query):
    return [entry["number"] for entry in read(client, **query)["pull_requests"]]


# One entry for a pull request


# @scenario review-records :: Several reviews of one pull request
def test_several_reviews_of_one_pull_request(client, rows):
    pull = rows.pull(7, title="Round the tax")
    rows.review(pull, findings=7, tokens=[200_000])
    rows.review(pull, state=FAILED, tokens=[60_000, 40_000])
    last = rows.review(pull, findings=3, tokens=[212_000], risk="low")
    assert read(client) == {"total": 1, "pull_requests": [{
        "review_id": last.id, "repository": SHOP, "number": 7, "title": "Round the tax", "author": "ben",
        "queued_at": "2026-01-10T12:03:00Z", "state": "done", "verdict": "not ready", "risk": "low", "findings": 3,
        "findings_before": 7, "reviews": 3, "tokens": 512_000, "url": f"https://github.com/{SHOP}/pull/7"}]}


# @scenario review-records :: First review of a pull request
def test_the_first_review_of_a_pull_request(client, rows):
    rows.review(rows.pull(), findings=3)
    entry = only_entry(client)
    assert (entry["findings"], entry["findings_before"], entry["reviews"]) == (3, None, 1)


# @scenario review-records :: Cancelled review between two verdicts
def test_a_cancelled_review_between_two_verdicts(client, rows):
    pull = rows.pull()
    rows.review(pull, findings=5)
    rows.review(pull, findings=7)
    rows.review(pull, state=CANCELLED)
    rows.review(pull, findings=3)
    entry = only_entry(client)
    assert (entry["findings"], entry["findings_before"], entry["reviews"]) == (3, 7, 4)


# @scenario review-records :: Last review has no verdict
@pytest.mark.parametrize("state", [WAITING, RUNNING, FAILED, CANCELLED])
def test_the_last_review_has_no_verdict(client, rows, state):
    pull = rows.pull()
    rows.review(pull, findings=5)
    rows.review(pull, findings=2)
    last = rows.review(pull, state=state)
    entry = only_entry(client)
    assert (entry["review_id"], entry["state"]) == (last.id, state.value)
    assert (entry["verdict"], entry["risk"], entry["findings"]) == (None, None, None)
    assert entry["findings_before"] == 2  # of the last earlier review with a verdict


# @scenario review-records :: Only the base branch was merged in
def test_only_the_base_branch_was_merged_in(client, rows):
    pull = rows.pull()
    rows.review(pull, findings=2, risk="high")
    rows.review(pull, findings=0, risk="low")
    last = rows.review(pull, **MERGED_IN)
    entry = only_entry(client)
    assert (entry["review_id"], entry["state"], entry["verdict"], entry["risk"]) == (last.id, "done", "ready", "low")
    assert (entry["findings"], entry["findings_before"], entry["reviews"]) == (0, 2, 3)


def test_the_base_branch_was_merged_in_twice_after_a_failed_review(client, rows):
    pull = rows.pull()
    rows.review(pull, findings=4, risk="low")
    rows.review(pull, state=FAILED)
    rows.review(pull, **MERGED_IN)
    rows.review(pull, **MERGED_IN)
    entry = only_entry(client)
    assert (entry["verdict"], entry["risk"], entry["findings"], entry["findings_before"]) == (
        "not ready", "low", 4, None)


def test_a_note_without_an_earlier_verdict(client, rows):
    rows.review(rows.pull(), note=DRY_RUN)
    entry = only_entry(client)
    assert (entry["state"], entry["verdict"], entry["risk"], entry["findings"], entry["findings_before"]) == (
        "done", None, None, None, None)


def test_a_dry_run_does_not_show_the_verdict_of_an_earlier_review(client, rows):
    pull = rows.pull()
    rows.review(pull, findings=2)
    rows.review(pull, findings=0, risk="low")
    last = rows.review(pull, note=DRY_RUN, commit="b")
    entry = only_entry(client)
    assert (entry["review_id"], entry["state"], entry["verdict"], entry["risk"]) == (last.id, "done", None, None)
    assert (entry["findings"], entry["findings_before"], entry["reviews"]) == (None, 0, 3)


# @scenario review-records :: Unknown tokens in the sum
def test_unknown_tokens_in_the_sum(client, rows):
    known, unknown, zero = rows.pull(1), rows.pull(2), rows.pull(3)
    rows.review(known, tokens=[100_000])
    rows.review(known, tokens=[None])
    rows.review(unknown, tokens=[None])
    rows.review(unknown)
    rows.review(zero, tokens=[0])
    assert {entry["number"]: entry["tokens"] for entry in read(client)["pull_requests"]} == {
        1: 100_000, 2: None, 3: 0}


def test_the_time_decides_which_review_is_the_last_one_and_then_the_id(client, rows, clock):
    noon = clock()
    earlier_id = rows.review(rows.pull(1), findings=1, at=noon + timedelta(hours=2))
    rows.review(earlier_id.pull_request, findings=2, at=noon + timedelta(hours=1))
    same_time = rows.pull(2)
    rows.review(same_time, findings=3, at=noon)
    larger_id = rows.review(same_time, findings=4, at=noon)
    entries = read(client)["pull_requests"]
    assert [(entry["review_id"], entry["findings"], entry["findings_before"]) for entry in entries] == [
        (earlier_id.id, 1, 2), (larger_id.id, 4, 3)]


def test_a_pull_request_without_a_review_is_not_in_the_list(client, rows):
    rows.pull()
    assert read(client) == {"total": 0, "pull_requests": []}


# Filters and pages


# @scenario review-records :: State of the last review
def test_the_state_of_the_last_review(client, rows):
    repaired, broken = rows.pull(1), rows.pull(2)
    rows.review(repaired, state=FAILED)
    rows.review(repaired, findings=0)
    rows.review(broken, findings=0)
    failed = rows.review(broken, state=FAILED)
    assert ids(client, state="failed") == ([failed.id], 1)


# @scenario review-records :: Period of the last review
def test_the_period_of_the_last_review(client, rows):
    later, earlier = rows.pull(1), rows.pull(2)
    rows.review(later, findings=1, at=datetime(2025, 12, 22, 9, tzinfo=UTC))
    rows.review(later, findings=1, at=datetime(2025, 12, 24, 9, tzinfo=UTC))
    inside = rows.review(earlier, findings=1, at=datetime(2025, 12, 23, 23, 59, tzinfo=UTC))
    assert ids(client, to="2025-12-23") == ([inside.id], 1)


@pytest.fixture
def sixty(session, clock):
    """60 pull requests: the even ones of `acme/shop` and the odd ones of `acme/other`. The last reviews are a minute
    apart. Their ids and the times of the first reviews fall, so that only the time of the last review gives the order.
    It gives the ids of the last reviews, the newest first."""
    repositories = [Repository(name=name, installed_at=clock()) for name in (SHOP, OTHER)]
    last = []
    for number in reversed(range(60)):
        pull = PullRequest(repository=repositories[number % 2], number=number + 1, title="Change", author="ben",
                           head_sha="a", opened_at=clock())
        session.add(Review(pull_request=pull, head_sha="a", state=CANCELLED,
                           queued_at=clock() - timedelta(minutes=number)))
        last.append(Review(pull_request=pull, head_sha="b", state=CANCELLED,
                           queued_at=clock() + timedelta(minutes=number)))
        session.add(last[-1])
        session.flush()
    session.commit()
    return [review.id for review in last]


# @scenario review-records :: Second page
def test_the_pages(client, sixty):
    assert ids(client) == (sixty[:50], 60)
    assert ids(client, page=2) == (sixty[50:], 60)
    for page in (3, 2 ** 31, 2 ** 80):
        assert ids(client, page=page) == ([], 60)


# @scenario review-records :: Filter by repository
def test_filter_by_repository(client, sixty):
    answer = read(client, repository=SHOP)
    assert ({entry["repository"] for entry in answer["pull_requests"]}, answer["total"]) == ({SHOP}, 30)
    assert [entry["review_id"] for entry in answer["pull_requests"]] == sixty[1::2]


# @scenario review-records :: Nothing found
def test_nothing_found(client, sixty):
    for query in ({"repository": "acme/unknown"}, {"author": "nobody"}, {"state": "running"}, {"from": "2027-01-01"}):
        assert read(client, **query) == {"total": 0, "pull_requests": []}


# The search


# @scenario review-records :: Search by the number
def test_search_by_the_number(client, rows):
    for number in (48, 481, 1048, 7):
        rows.review(rows.pull(number))
    assert numbers(client, search="#48") == [481, 48]
    assert numbers(client, search="48") == [1048, 481, 48]


# @scenario list-controls :: Search over all pages
def test_search_over_all_pages(client, rows, session, sixty):
    wanted = session.get_one(Review, sixty[55])  # on page 2
    wanted.pull_request.title = "Round tax to two digits"
    session.commit()
    assert ids(client, search="round TAX") == ([wanted.id], 1)


# @scenario list-controls :: Signs with a meaning in a search
@pytest.mark.parametrize("search, title, other", [
    ("100%", "Give 100% back", "Give 100 times back"), ("a_b", "Rename a_b", "Rename acb"),
    ("a\\b", "Path a\\b", "Path ab"), ("a/b", "Path a/b", "Path ab")])
def test_signs_with_a_meaning_in_a_search(client, rows, search, title, other):
    found = rows.review(rows.pull(1, title=title))
    rows.review(rows.pull(2, title=other))
    assert ids(client, search=search) == ([found.id], 1)


def test_the_search_and_the_filters_together(client, rows):
    wanted = rows.review(rows.pull(1, title="Tax"), state=FAILED)
    rows.review(rows.pull(2, title="Tax"), state=DONE)
    rows.review(rows.pull(3, title="Basket"), state=FAILED)
    rows.review(rows.pull(1, OTHER, title="Tax"), state=FAILED)
    assert ids(client, search="tax", state="failed", repository=SHOP) == ([wanted.id], 1)
    assert ids(client, search="") == ids(client)
    assert ids(client, search="unknown") == ([], 0)


# The order


# @scenario review-records :: Order by the pull request
def test_order_by_the_pull_request(client, rows):
    for number, repository in ((2, "acme/b"), (10, "acme/a"), (9, "acme/a"), (1, "acme/C")):
        rows.review(rows.pull(number, repository))
    expected = [("acme/a", 9), ("acme/a", 10), ("acme/b", 2), ("acme/C", 1)]
    for direction, order in (("asc", expected), ("desc", expected[::-1])):
        answer = read(client, sort="pull_request", direction=direction)
        assert [(entry["repository"], entry["number"]) for entry in answer["pull_requests"]] == order


# @scenario review-records :: Equal values
@pytest.mark.parametrize("direction", ["asc", "desc"])
def test_equal_values(client, rows, session, sixty, direction):
    for review_id in sixty:
        review = session.get_one(Review, review_id)
        review.ready, review.queued_at = True, rows.clock()
    session.commit()
    pages = [ids(client, sort="findings", direction=direction, page=page) for page in (1, 2)]
    assert [(len(found), total) for found, total in pages] == [(50, 60), (10, 60)]
    assert pages[0][0] + pages[1][0] == sorted(sixty, reverse=direction == "desc")  # the id decides


# @scenario review-records :: Unknown column
@pytest.mark.parametrize("query, field", [
    ({"sort": "risk"}, "sort"), ({"sort": "title; DROP TABLE reviews"}, "sort"), ({"sort": ""}, "sort"),
    ({"sort": "tokens", "direction": "up"}, "direction"), ({"search": "a\0"}, "search"),
    ({"search": "x" * 201}, "search")])
def test_an_unknown_column_and_a_wrong_search(client, query, field):
    answer = client.get(REVIEWS, params=query)
    assert (answer.status_code, answer.json()["error"]["field"]) == (422, field)


def test_the_longest_search(client, rows):
    found = rows.review(rows.pull(title="x" * 200))
    assert ids(client, search="x" * 200) == ([found.id], 1)


# @scenario list-controls :: Sort over all pages
def test_sort_over_all_pages(client, session, sixty, clock):
    most = sixty[55]  # on page 2
    session.add_all(Attempt(review_id=review_id, number=1, started_at=clock(), tokens=900 if review_id == most else 5)
                    for review_id in sixty)
    session.commit()
    found, total = ids(client, sort="tokens", direction="desc")
    assert (found[0], len(found), total) == (most, 50, 60)


# @scenario list-controls :: Entry without a value
def test_an_entry_without_a_value_is_the_last_one(client, rows):
    rows.review(rows.pull(1), tokens=[None])
    rows.review(rows.pull(2), findings=2, tokens=[10])
    rows.review(rows.pull(3), findings=0, tokens=[0])
    rows.review(rows.pull(4), findings=10, tokens=[9])
    assert numbers(client, sort="tokens", direction="desc") == [2, 4, 3, 1]
    assert numbers(client, sort="tokens", direction="asc") == [3, 4, 2, 1]
    assert numbers(client, sort="findings", direction="desc") == [4, 2, 3, 1]
    assert numbers(client, sort="findings", direction="asc") == [3, 2, 4, 1]


def test_order_by_the_other_columns(client, rows):
    first, second, third, nobody = (
        rows.pull(number, author=author) for number, author in enumerate(["maria", "Alex", "boris", None], 1))
    for pull, reviews in ((first, 2), (second, 3), (third, 1), (nobody, 4)):
        for _ in range(reviews):
            rows.review(pull)
    assert numbers(client, sort="author", direction="asc") == [2, 3, 1, 4]
    assert numbers(client, sort="author", direction="desc") == [1, 3, 2, 4]
    assert numbers(client, sort="reviews", direction="desc") == [4, 2, 1, 3]
    assert numbers(client, sort="reviews", direction="asc") == [3, 1, 2, 4]
    assert numbers(client, sort="queued_at", direction="asc") == [1, 2, 3, 4]
    assert numbers(client, sort="queued_at", direction="desc") == numbers(client) == [4, 3, 2, 1]


# The history in the answer of one review


def history(client, review):
    """The history and its sum of tokens."""
    answer = client.get(f"{REVIEWS}/{review.id}")
    assert answer.status_code == 200, answer.text
    return answer.json()["history"], answer.json()["history_tokens"]


# @scenario review-records :: Reviews of the pull request
def test_the_reviews_of_the_pull_request(client, rows):
    pull = rows.pull()
    first = rows.review(pull, findings=2, tokens=[100, 200], commit="a1")
    second = rows.review(pull, state=FAILED, tokens=[None], commit="b2")
    third = rows.review(pull, findings=0, tokens=[1_000], commit="c3")
    assert history(client, second) == ([
        {"id": third.id, "number": 3, "state": "done", "verdict": "ready", "findings": 0, "commit": "c3",
         "queued_at": "2026-01-10T12:03:00Z"},
        {"id": second.id, "number": 2, "state": "failed", "verdict": None, "findings": None, "commit": "b2",
         "queued_at": "2026-01-10T12:02:00Z"},
        {"id": first.id, "number": 1, "state": "done", "verdict": "not ready", "findings": 2, "commit": "a1",
         "queued_at": "2026-01-10T12:01:00Z"}], 1_300)
    assert history(client, first) == history(client, second) == history(client, third)


# @scenario review-records :: Other pull requests are left out
def test_the_history_leaves_out_other_pull_requests(client, rows):
    own = rows.review(rows.pull(5), tokens=[10])
    rows.review(rows.pull(5, OTHER), tokens=[500])
    rows.review(rows.pull(6), tokens=[70])
    found, tokens = history(client, own)
    assert ([(review["id"], review["number"]) for review in found], tokens) == ([(own.id, 1)], 10)


def test_a_history_without_tokens_and_with_a_merge_of_the_base_branch(client, rows):
    pull = rows.pull()
    rows.review(pull, findings=1)
    last = rows.review(pull, **MERGED_IN)
    found, tokens = history(client, last)
    assert [(review["state"], review["verdict"], review["findings"]) for review in found] == [
        ("done", None, None), ("done", "not ready", 1)]
    assert tokens is None


def test_the_history_is_in_the_order_of_time_and_then_of_the_id(client, rows, clock):
    pull, noon = rows.pull(), clock()
    latest = rows.review(pull, at=noon + timedelta(hours=1))
    first, second = rows.review(pull, at=noon), rows.review(pull, at=noon)
    found, _ = history(client, first)
    assert [(review["id"], review["number"]) for review in found] == [(latest.id, 3), (second.id, 2), (first.id, 1)]


# The effort of the database


def test_the_number_of_statements_with_2000_reviews(client, rows, session, engine):
    """It is the same as with one review, for the list in each form and for one review with its history."""
    statements = []
    sa.event.listen(engine, "before_cursor_execute", lambda *args: statements.append(args[2]))
    first = rows.review(rows.pull(10_000), findings=1, tokens=[1])
    paths = [REVIEWS, f"{REVIEWS}?page=2&state=done&search=change&sort=tokens", f"{REVIEWS}/{first.id}"]

    def count():
        counts = []
        for path in paths:
            statements.clear()
            assert client.get(path).status_code == 200
            counts.append(len(statements))
        return counts

    before = count()
    pulls = [first.pull_request] + [
        PullRequest(repository=first.pull_request.repository, number=number, title="Change", author="ben",
                    head_sha="a", opened_at=rows.clock()) for number in range(1, 400)]
    reviews = [Review(pull_request=pull, head_sha="a", state=DONE, ready=True, risk="low", queued_at=rows.clock())
               for pull in pulls for _ in range(5)][1:]
    session.add_all(reviews)
    session.flush()
    session.add_all(Attempt(review_id=review.id, number=1, started_at=rows.clock(), tokens=1) for review in reviews)
    session.commit()
    assert session.scalar(sa.select(sa.func.count(Review.id))) == 2000
    assert read(client)["total"] == 400
    assert count() == before
