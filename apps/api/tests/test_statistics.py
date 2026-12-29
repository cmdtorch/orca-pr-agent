"""The statistics. Each test makes its own rows, with data on both sides of every border. The time is 2026-01-10 12:00
UTC."""
from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa
from platform_api.db.models import Attempt, Finding, PullRequest, PullRequestState, Repository, Review, ReviewState
from sqlalchemy.orm import Session

STATISTICS = "/api/v1/statistics"
SHOP, OTHER = "acme/shop", "acme/other"
HOUR, DAY = 3600, 86400
NOTHING = {"reviews": 0, "pull_requests": 0, "findings": 0, "ready_percent": None,
           "tokens": None, "tokens_per_review": None}
NO_TIMES = {"first_review_seconds": None, "merge_seconds": None, "review_seconds": None}


def at(day, time="12:00"):
    """A time in January 2026; a day before it is 0 or less."""
    return datetime.fromisoformat(f"2026-01-01T{time}").replace(tzinfo=UTC) + timedelta(days=day - 1)


class Rows:
    """Saves the rows of a test."""

    def __init__(self, session):
        self.session = session

    def repository(self, name, **values):
        repository = self.session.scalar(sa.select(Repository).filter_by(name=name))
        if not repository:
            repository = Repository(name=name, installed_at=at(-1000), **values)
            self.session.add(repository)
        return repository

    def pull(self, number, repository=SHOP, author="ben", opened=at(-500), merged=None, **values):
        """An open pull request, or a merged one. The default time of opening is before every period."""
        state = {"state": PullRequestState.MERGED, "merged_at": merged, "closed_at": merged} if merged else {}
        pull = PullRequest(repository=self.repository(repository), number=number, title=f"Change {number}",
                           author=author, head_sha="a", opened_at=opened, **state | values)
        self.session.add(pull)
        self.session.commit()
        return pull

    def review(self, pull, published=at(10), ready=True, findings=(), tokens=(), **values):
        """A published review. `findings`: (severity, category), and False for one that was not confirmed. `tokens`:
        the number of each attempt."""
        review = Review(**{"pull_request": pull, "head_sha": "a", "state": ReviewState.DONE, "queued_at": at(10),
                           "published_at": published, "ready": ready} | values)
        review.findings = [
            Finding(severity=severity, category=category, confidence=9 if confirmed else 4, confirmed=confirmed,
                    title="Problem", text="Text", file="shop.py", line=1)
            for severity, category, confirmed in ((*item, True)[:3] for item in findings)]
        review.attempts = [Attempt(number=number, started_at=at(10), tokens=used)
                           for number, used in enumerate(tokens, 1)]
        self.session.add(review)
        self.session.commit()
        return review


@pytest.fixture
def rows(session):
    return Rows(session)


def read(client, **query):
    answer = client.get(STATISTICS, params=query)
    assert answer.status_code == 200, answer.text
    return answer.json()


def group(name, reviews=0, pull_requests=0, open=0, findings=0, critical=0, ready=0, tokens=None,
          per_review=None):
    return {"name": name, "reviews": reviews, "pull_requests": pull_requests, "open_pull_requests": open,
            "findings": findings, "critical_findings": critical, "ready_reviews": ready,
            "tokens": tokens, "tokens_per_review": per_review}


# Totals


# @scenario review-records :: Totals
def test_the_totals(client, rows):
    first, second, third = rows.pull(1), rows.pull(2), rows.pull(1, OTHER)  # the same number in two repositories
    rows.review(first, at(9), ready=False, findings=[("critical", "bug"), ("minor", "tests")])
    rows.review(first, at(10), ready=False, findings=[("major", "bug")])
    rows.review(second, ready=False, findings=[("minor", "bug"), ("minor", "bug", False)])
    rows.review(third, ready=True)
    outside = rows.pull(4)
    rows.review(outside, at(8, "23:59"), findings=[("critical", "bug")])
    rows.review(outside, at(11, "00:00"), findings=[("critical", "bug")])
    assert read(client, days=2)["totals"] == {
        "reviews": 4, "pull_requests": 3, "findings": 5, "ready_percent": 25, "tokens": None,
        "tokens_per_review": None}


def test_the_totals_of_one_repository(client, rows):
    rows.review(rows.pull(1), ready=False, findings=[("major", "bug")])
    shop = rows.pull(2, opened=at(10, "10:00"), merged=at(10, "11:00"))
    rows.review(shop, at(10, "10:30"), duration_seconds=10)
    other = rows.pull(1, OTHER, author="carl", opened=at(10, "01:00"), merged=at(10, "09:00"))
    rows.review(other, at(10, "05:00"), findings=[("critical", "data")], duration_seconds=100)
    rows.pull(2, OTHER, author="carl")
    answer = read(client, days=1, repository=OTHER)
    assert answer == {
        "from": "2026-01-10", "to": "2026-01-10",
        "totals": {"reviews": 1, "pull_requests": 1, "findings": 1, "ready_percent": 100, "tokens": None,
                   "tokens_per_review": None},
        "medians": {"first_review_seconds": 4 * HOUR, "merge_seconds": 8 * HOUR, "review_seconds": 100},
        "days": [{"day": "2026-01-10", "reviews": 1}],
        "severities": [{"name": "critical", "findings": 1}, {"name": "major", "findings": 0},
                       {"name": "minor", "findings": 0}],
        "categories": [{"name": "data", "findings": 1}],
        "repositories": [group(OTHER, 1, 1, 1, 1, 1, 1)], "authors": [group("carl", 1, 1, 1, 1, 1, 1)]}


# Times


# @scenario review-records :: Times
def test_the_median_times(client, rows):
    # Opened in the period, with the first review after 1, 3 and 10 hours.
    opened = rows.pull(1, opened=at(9, "00:00"))
    rows.review(opened, at(9, "05:00"), duration_seconds=10)  # the second one, saved first
    rows.review(opened, at(9, "01:00"), duration_seconds=30)
    rows.review(rows.pull(2, opened=at(9, "10:00"), draft=True, author=None), at(9, "13:00"))  # without a duration
    rows.review(rows.pull(3, opened=at(10, "00:00")), at(10, "10:00"), duration_seconds=50)
    # Not in the first median: opened before the period, or not reviewed.
    early = rows.pull(4, opened=at(8, "23:59:59.999999"))
    rows.review(early, at(8, "23:59:59.999999"), duration_seconds=1000)
    rows.review(early, at(10), duration_seconds=70)
    rows.pull(5, opened=at(9))
    rows.review(rows.pull(6, opened=at(9)), None, state=ReviewState.FAILED, ready=None, finished_at=at(10))
    # Merged in the period after 8 days and after 12 hours, with and without a review.
    rows.review(rows.pull(7, opened=at(1, "00:00"), merged=at(9, "00:00")), at(1, "01:00"), duration_seconds=2000)
    rows.pull(8, opened=at(8, "12:00"), merged=at(9, "00:00"))
    # Not in the second median: merged before the period, or closed without a merge.
    rows.pull(9, opened=at(1), merged=at(8, "23:59:59.999999"))
    rows.pull(10, opened=at(1), state=PullRequestState.CLOSED, closed_at=at(10))
    assert read(client, days=2)["medians"] == {
        "first_review_seconds": 3 * HOUR, "merge_seconds": 4.25 * DAY, "review_seconds": 40}


def test_each_median_can_be_empty(client, rows):
    rows.review(rows.pull(1), at(10))  # opened before the period, not merged, without a duration
    answer = read(client, days=1)
    assert (answer["totals"]["reviews"], answer["medians"]) == (1, NO_TIMES)


# The period


# @scenario review-records :: Border of the period
def test_the_border_of_the_period(client, rows):
    rows.review(rows.pull(1), at(10, "00:00"))
    rows.review(rows.pull(2), at(9, "23:59"))
    answer = read(client, days=1)
    assert (answer["totals"]["reviews"], answer["days"]) == (1, [{"day": "2026-01-10", "reviews": 1}])
    assert read(client, days=2)["days"] == [{"day": "2026-01-09", "reviews": 1}, {"day": "2026-01-10", "reviews": 1}]


def test_the_days_do_not_depend_on_the_time_zone_of_the_database(client, rows, engine):
    rows.review(rows.pull(1), at(10, "00:00"))
    rows.review(rows.pull(2), at(9, "23:59"))

    def set_time_zone(connection, *_):
        connection.execute("SET TIME ZONE 'Asia/Baku'")
        connection.commit()

    sa.event.listen(engine, "checkout", set_time_zone)
    assert read(client, days=2)["days"] == [{"day": "2026-01-09", "reviews": 1}, {"day": "2026-01-10", "reviews": 1}]


def test_the_period_without_a_number_and_the_longest_one(client, rows):
    for number, published in enumerate([at(10), at(-19, "00:00"), at(-20, "23:59"), at(-354, "00:00"),
                                        at(-355, "23:59")], 1):
        rows.review(rows.pull(number), published)
    answer, longest = read(client), read(client, days=365)
    assert (answer["from"], answer["to"], len(answer["days"]), answer["totals"]["reviews"]) == (
        "2025-12-12", "2026-01-10", 30, 2)
    assert (longest["from"], longest["to"], len(longest["days"]), longest["totals"]["reviews"]) == (
        "2025-01-11", "2026-01-10", 365, 4)


# @scenario review-records :: Wrong period
@pytest.mark.parametrize("query, field", [
    ({"days": 0}, "days"), ({"days": 366}, "days"), ({"days": -1}, "days"), ({"days": "x"}, "days"),
    ({"repository": "\0"}, "repository")])
def test_a_wrong_period(client, query, field):
    answer = client.get(STATISTICS, params=query)
    assert (answer.status_code, answer.json()["error"]["field"]) == (422, field)


# @scenario review-records :: Review that was not published
def test_only_published_reviews_count(client, rows):
    pull = rows.pull(1)
    rows.review(pull, at(10))
    for state in (ReviewState.FAILED, ReviewState.CANCELLED):
        rows.review(pull, None, state=state, ready=None, finished_at=at(10))
    rows.review(pull, None, ready=None, finished_at=at(10), note="Only the base branch was merged in", url="https://x")
    answer = read(client)
    assert (answer["totals"]["reviews"], answer["days"][-1]["reviews"]) == (1, 1)
    assert answer["repositories"] == [group(SHOP, reviews=1, pull_requests=1, open=1, ready=1)]


# Groups


# @scenario review-records :: Groups
def test_the_groups(client, rows):
    first, second = rows.pull(1), rows.pull(2, author="carl", merged=at(9))
    rows.review(first, at(8), ready=False, findings=[("critical", "bug"), ("critical", "data"), ("minor", "bug")])
    rows.review(first, at(10), findings=[("minor", "bug", False)])
    rows.review(second, at(10), ready=False, findings=[("major", "tests"), ("critical", "bug", False)])
    rows.review(rows.pull(1, OTHER, author="carl", draft=True), at(10))
    rows.review(rows.pull(2, OTHER, author=None), at(10), ready=False, findings=[("minor", "data")])
    # Outside the period: only the open pull requests count.
    rows.review(rows.pull(3, author="dora"), at(7, "23:59"), findings=[("critical", "api")])
    rows.pull(3, "acme/tools", author="dora")
    rows.review(rows.pull(4, "acme/old", author="emil", merged=at(1)), at(1), findings=[("critical", "api")])
    answer = read(client, days=3)
    assert answer["days"] == [{"day": "2026-01-08", "reviews": 1}, {"day": "2026-01-09", "reviews": 0},
                              {"day": "2026-01-10", "reviews": 4}]
    assert answer["severities"] == [{"name": "critical", "findings": 3}, {"name": "major", "findings": 1},
                                    {"name": "minor", "findings": 3}]
    assert answer["categories"] == [{"name": "bug", "findings": 4}, {"name": "data", "findings": 2},
                                    {"name": "tests", "findings": 1}]
    assert answer["repositories"] == [
        group(SHOP, reviews=3, pull_requests=2, open=2, findings=6, critical=3, ready=1),
        group(OTHER, reviews=2, pull_requests=2, open=2, findings=1, critical=0, ready=1),
        group("acme/tools", open=1)]
    assert answer["authors"] == [
        group("ben", reviews=2, pull_requests=1, open=1, findings=4, critical=2, ready=1),
        group("carl", reviews=2, pull_requests=2, open=1, findings=2, critical=1, ready=1),
        group(None, reviews=1, pull_requests=1, open=1, findings=1),
        group("dora", open=2)]
    assert answer["totals"] == {"reviews": 5, "pull_requests": 4, "findings": 7, "ready_percent": 40,
                                "tokens": None, "tokens_per_review": None}


# Tokens


def tokens(client, **query):
    """{repository, or "all": (reviews, tokens, tokens per review)}"""
    answer = read(client, **query)
    groups = {group["name"]: group for group in answer["repositories"]} | {"all": answer["totals"]}
    return {name: (group["reviews"], group["tokens"], group["tokens_per_review"]) for name, group in groups.items()}


# @scenario review-tokens :: Tokens of a period
# @scenario review-tokens :: Tokens by repository
def test_the_tokens_by_repository_and_of_the_period(client, rows):
    pull = rows.pull(1)
    rows.review(pull, at(4, "00:00"), tokens=[40_000, None, 60_000])  # the sum over the attempts
    rows.review(pull, at(10), tokens=[300_000])
    rows.review(rows.pull(1, OTHER, author="carl"), at(10), tokens=[200_000])
    # Not of the period, or not published.
    rows.review(pull, at(3, "23:59"), tokens=[1_000_000])
    rows.review(pull, None, state=ReviewState.FAILED, ready=None, finished_at=at(10), tokens=[5_000_000])
    assert tokens(client, days=7) == {
        SHOP: (2, 400_000, 200_000), OTHER: (1, 200_000, 200_000), "all": (3, 600_000, 200_000)}
    assert tokens(client, days=8)["all"] == (4, 1_600_000, 400_000)
    assert tokens(client, days=7, repository=OTHER) == {OTHER: (1, 200_000, 200_000), "all": (1, 200_000, 200_000)}
    assert [(author["name"], author["tokens"]) for author in read(client, days=7)["authors"]] == [
        ("ben", 400_000), ("carl", 200_000)]


# @scenario review-tokens :: Only unknown tokens
# @scenario review-tokens :: Average with unknown tokens
def test_unknown_tokens(client, rows):
    """A review without a number counts as a review, and not in the sum or the average. Without any number both are
    null, and 0 is a number."""
    rows.review(rows.pull(1), tokens=[100_000])
    rows.review(rows.pull(2), tokens=[None])
    rows.review(rows.pull(1, OTHER), tokens=[])
    rows.review(rows.pull(1, "acme/zero"), tokens=[0])
    assert tokens(client) == {
        SHOP: (2, 100_000, 100_000), OTHER: (1, None, None), "acme/zero": (1, 0, 0), "all": (4, 100_000, 50_000)}
    assert tokens(client, repository=OTHER)["all"] == (1, None, None)


def test_big_numbers_of_tokens(client, rows):
    """More than an integer of the database holds. The average is not rounded."""
    for number, used in enumerate([2_000_000_000, 2_000_000_001], 1):
        rows.review(rows.pull(number), tokens=[used])
    assert tokens(client)[SHOP] == (2, 4_000_000_001, 2_000_000_000.5)


def test_open_pull_requests_only_of_repositories_that_are_on(client, rows):
    """As in the list of open pull requests: the bot does not learn any more when the others are closed."""
    rows.repository("acme/off", is_on=False)
    rows.repository("acme/removed", removed_at=at(9))
    rows.review(rows.pull(1, "acme/off"), at(10))
    rows.pull(2, "acme/removed")
    rows.pull(3)
    answer = read(client)
    assert answer["repositories"] == [group("acme/off", reviews=1, pull_requests=1, ready=1), group(SHOP, open=1)]
    assert answer["authors"] == [group("ben", reviews=1, pull_requests=1, open=1, ready=1)]


# @scenario review-records :: No data
@pytest.mark.parametrize("query", [{}, {"repository": "acme/unknown"}])
def test_no_data(client, rows, query):
    if query:
        rows.review(rows.pull(1), at(10))
    else:
        rows.review(rows.pull(1, opened=at(-60), merged=at(-50)), at(-55), duration_seconds=5,
                    findings=[("major", "bug")])
    assert read(client, days=2, **query) == {
        "from": "2026-01-09", "to": "2026-01-10", "totals": NOTHING, "medians": NO_TIMES,
        "days": [{"day": "2026-01-09", "reviews": 0}, {"day": "2026-01-10", "reviews": 0}],
        "severities": [{"name": name, "findings": 0} for name in ("critical", "major", "minor")],
        "categories": [], "repositories": [], "authors": []}


def test_the_parts_agree_while_the_worker_publishes(client, rows, engine):
    """A review that is saved between two queries is in no part of the answer."""
    pull_request_id = rows.pull(1).id
    rows.review(rows.pull(2), at(10), findings=[("major", "bug")])
    published = []

    def publish(connection, cursor, statement, *_):
        if "findings" in statement and not published:
            published.append(statement)
            with Session(engine) as session:
                Rows(session).review(session.get_one(PullRequest, pull_request_id), at(10),
                                     findings=[("critical", "bug")])

    sa.event.listen(engine, "after_cursor_execute", publish)
    answer = read(client, days=1)
    assert published
    assert (answer["totals"]["reviews"], answer["totals"]["findings"], answer["days"][0]["reviews"],
            sum(item["findings"] for item in answer["severities"]), answer["authors"][0]["reviews"]) == (1, 1, 1, 1, 1)
    assert read(client, days=1)["totals"]["reviews"] == 2


# @scenario user-access :: Data without a session
def test_the_statistics_without_a_session(browser):
    answer = browser().get(STATISTICS)
    assert (answer.status_code, answer.json()) == (401, {"error": {"text": "Sign in first", "field": None}})
