"""The repositories and their switch, and the settings of the team leads, from the request to what the reviewer gets. A
test that takes `real` uses the real bridge.py, and the other ones use its stub."""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
import sqlalchemy as sa
from github_events import github  # noqa: F401
from platform_api.db.models import CommonSetting, LogEntry, Repository, RepositorySetting, Review, ReviewState
from platform_api.settings_api import values
from platform_api.worker.worker import Pace
from real_reviewer import answer, finding, real_reviewer, real_settings  # noqa: F401
from test_events import handled, reviews, rows  # noqa: F401
from worker_support import (  # noqa: F401
    failure,
    full_server,
    queue,
    reviewer,
    start_worker,
    until,
    worker_settings,
)

WAITING, RUNNING, DONE, FAILED, CANCELLED = ReviewState
SHOP, API, OLD = "acme/shop", "acme/api", "acme/old"
COMMON, REPOSITORIES = "/api/v1/settings", "/api/v1/repositories"
OF_SHOP, OF_API = f"{REPOSITORIES}/{SHOP}/settings", f"{REPOSITORIES}/{API}/settings"
PENDING, ENDED = ("pending", "Review in progress"), ("error", "The review was cancelled")
APPROVAL = {"approve_others": False, "approve_max_changed_lines": 500, "approve_needs_ci": True,
            "approve_block_sensitive": ["Migrations", "Dependencies", "CI and deployment"]}
CLAUDE = """#!{python}
import json, sys
with open({asked!r}, "a") as file:
    file.write(json.dumps([sys.argv, sys.stdin.read()]) + "\\n")
print(json.dumps({{"type": "result", **json.load(open({answer!r}))}}))
"""


@pytest.fixture
def settings(request):
    """The API uses the same reviewer as the worker."""
    return request.getfixturevalue("real_settings" if "real" in request.fixturenames else "worker_settings")


@pytest.fixture
def repositories(session, clock):
    """`acme/shop` and `acme/api`: on, and installed an hour ago."""
    found = [Repository(name=name, installed_at=clock() - timedelta(hours=1)) for name in (SHOP, API)]
    session.add_all(found)
    session.commit()
    return found


@pytest.fixture
def shop(repositories):
    return repositories[0]


class Real:
    """The real reviewer with the pull request 1 of `acme/shop`. Its `claude` notes what it gets."""

    def __init__(self, reviewer, settings, start_worker, session):  # noqa: F811
        self.reviewer, self.settings, self.start_worker, self.session = reviewer, settings, start_worker, session
        self.asked = reviewer.folder / "asked.jsonl"
        (reviewer.folder / "bin" / "claude").write_text(CLAUDE.format(
            python=sys.executable, asked=str(self.asked), answer=str(reviewer.answer_file)))
        # `acme/api` has no `.pr-review.json`, and that was read just now: the stub of GitHub knows only `acme/shop`.
        cache = reviewer.folder / "auto-review" / "data" / "acme__api" / "repo-settings.json"
        cache.parent.mkdir()
        cache.write_text(json.dumps({"at": time.time(), "settings": {}}))
        self.configure, self.write_repo_file = reviewer.bot.configure, reviewer.bot.write_repo_file

    def review(self, **changes):
        """The worker reviews the pull request. Gives the review, the options of `claude` and the prompt."""
        repository = self.session.scalars(sa.select(Repository).filter_by(name=SHOP)).one()
        repository.installed_at = datetime.fromisoformat(self.reviewer.pr.created_at) - timedelta(hours=1)
        self.session.commit()
        self.reviewer.answers({"structured_output": answer(**changes)})
        self.start_worker(self.settings)

        def ended():
            found = repository_reviews(self.session)
            return found and found[0].state is DONE and found[0]
        review = until(ended)
        [[options, prompt]] = [json.loads(line) for line in self.asked.read_text().splitlines()]
        return review, dict(zip(options[1:], options[2:], strict=False)), prompt


def repository_reviews(session):
    session.rollback()
    session.expire_all()
    return session.scalars(sa.select(Review)).all()


@pytest.fixture
def real(real_reviewer, real_settings, start_worker, session, repositories):  # noqa: F811
    return Real(real_reviewer, real_settings, start_worker, session)


@pytest.fixture
def log(session):
    """`log()`: the actions of the team leads, as (login, text, repository)."""
    def log():
        session.rollback()
        return [tuple(row) for row in session.execute(
            sa.select(LogEntry.login, LogEntry.text, Repository.name).outerjoin(LogEntry.repository)
            .where(LogEntry.login.is_not(None)).order_by(LogEntry.id))]
    return log


@pytest.fixture
def saved(session):
    """`saved()`: the values of the team leads in the database: (common, {repository: values})."""
    def saved():
        session.rollback()
        session.expire_all()
        of_repositories = {}
        for row in session.scalars(sa.select(RepositorySetting)):
            of_repositories.setdefault(row.repository.name, {})[row.key] = row.value
        return {row.key: row.value for row in session.scalars(sa.select(CommonSetting))}, of_repositories
    return saved


def result(answer):
    return answer.status_code, answer.json()


def error(status, text, field=None):
    return status, {"error": {"text": text, "field": field}}


def switch(client, repository, to):
    return client.post(f"{REPOSITORIES}/{repository}/turn-{to}")


def change(client, path, *remove, **values):
    return client.patch(path, json={"set": values, "remove": list(remove)})


def refused(answer):
    """The setting that an answer 422 names. The text names it too."""
    assert answer.status_code == 422, answer.text
    found = answer.json()["error"]
    assert found["field"] in found["text"]
    return found["field"]


def in_use(client, path):
    """{setting: (value in use, its place)}"""
    answer = client.get(path)
    assert answer.status_code == 200, answer.text
    return {name: (item["value"], item["source"]) for name, item in answer.json()["settings"].items()}


def is_on(session, repository):
    session.rollback()
    return session.scalar(sa.select(Repository.is_on).filter_by(name=repository))


# The switch


# @scenario repository-settings :: Turn a repository off
def test_turn_a_repository_off(client, queue, reviewer, start_worker, session, log):  # noqa: F811
    reviewer.pull(2, head="b", failures=[failure("overloaded")])
    waiting = queue.commit(queue.pull_request(2, head="b"), "b")
    start_worker()
    until(lambda: waiting.state is WAITING and waiting.error, waiting)  # between two attempts
    reviewer.hold("asked")
    running = queue.waiting(1)
    reviewer.wait_for("asked")
    assert result(switch(client, SHOP, "off")) == (
        200, {"name": SHOP, "is_on": False, "turned_off_by": "team_lead", "own_rules": 0})
    session.expire_all()
    assert (waiting.state, waiting.cancel_reason, waiting.cancelled_by) == (
        CANCELLED, "The repository was turned off", None)
    until(lambda: reviewer.statuses("b") == [PENDING, ENDED])
    assert (running.state, running.cancel_requested_at) == (RUNNING, None)
    reviewer.release("asked")
    until(lambda: running.state is not RUNNING, running)
    assert (running.state, running.published_at is not None, reviewer.reviews) == (DONE, True, ["a"])
    assert is_on(session, SHOP) is False
    assert log() == [("anna", "The repository was turned off", SHOP)]
    cancelled = session.scalars(sa.select(LogEntry).filter_by(login=None, pull_request_number=2, problem=False)).all()
    assert "The review was cancelled: The repository was turned off" in [entry.text for entry in cancelled]


# @scenario repository-settings :: Turn a repository on
def test_turn_a_repository_on(
        client, full_server, repositories, github, reviews, session, log):  # noqa: F811
    full_server.repositories(SHOP, API)
    full_server.reviewer.pull(1, state="CLOSED")
    assert switch(client, SHOP, "off").status_code == 200
    full_server.start().wait_for_sweep()
    assert result(switch(client, SHOP, "on")) == (
        200, {"name": SHOP, "is_on": True, "turned_off_by": None, "own_rules": 0})
    assert is_on(session, SHOP) is True
    until(lambda: full_server.running.sweeps == 2)  # it cannot find the pull request that opens now
    assert reviews() == []
    full_server.reviewer.pull(5, head="c5")
    github.pull_request("opened", 5, "c5")
    until(reviews)
    assert rows(reviews()) == [(5, "c5", WAITING)]
    assert log() == [("anna", "The repository was turned off", SHOP), ("anna", "The repository was turned on", SHOP)]


# @scenario repository-settings :: Pull request opened while the repository was off
def test_a_pull_request_opened_while_the_repository_was_off(
        client, full_server, repositories, github, handled, reviews):  # noqa: F811
    full_server.repositories(SHOP, API)
    assert switch(client, SHOP, "off").status_code == 200
    full_server.start().wait_for_sweep()
    github.pull_request("opened", 1, "a")
    handled()
    full_server.sweep()
    assert reviews() == []
    assert switch(client, SHOP, "on").status_code == 200
    until(reviews)  # the switch starts the timer at once
    assert rows(reviews()) == [(1, "a", WAITING)]


# @scenario repository-settings :: Turn an unknown repository off
def test_an_unknown_repository(client, repositories, session, clock, reviewer, log):  # noqa: F811
    repositories[1].removed_at = clock()
    session.commit()
    for name in ("acme/other", API, "ACME/shop", "acme/%00"):
        for to in ("off", "on"):
            assert result(switch(client, name, to)) == error(404, "The repository does not exist")
    session.expire_all()
    assert [repository.is_on for repository in repositories] == [True, True]
    assert (reviewer.calls("settings"), log()) == ([], [])


# @scenario repository-settings :: Repository in the skip list of the server
@pytest.mark.parametrize("was_on", [True, False])
def test_a_repository_in_the_skip_list(client, shop, reviewer, session, log, was_on):  # noqa: F811
    shop.is_on = was_on
    session.commit()
    reviewer.settings(skip_repos=["*/shop"])
    assert result(switch(client, SHOP, "on")) == error(409, "The server file turns this repository off")
    assert (is_on(session, SHOP), log()) == (was_on, [])


def test_turn_off_twice(client, shop, log):
    first = switch(client, SHOP, "off")
    assert result(switch(client, SHOP, "off")) == result(first)
    assert log() == [("anna", "The repository was turned off", SHOP)]


def test_the_switch_while_the_reviewer_does_not_answer(client, shop, reviewer, session):  # noqa: F811
    reviewer.breaks("settings", "no answer for model-token-of-the-test")
    assert switch(client, SHOP, "off").status_code == 200
    assert result(switch(client, SHOP, "on")) == error(
        502, "The settings of the server were not read: no answer for ***")
    assert is_on(session, SHOP) is False


# @scenario user-access :: Request from another site
def test_a_request_from_another_site(client, queue, session, log):  # noqa: F811
    review = queue.waiting(1)
    path = f"{REPOSITORIES}/{SHOP}/turn-off"
    answer = client.post(path, headers={"Origin": "https://evil.example.com"})
    assert result(answer) == error(403, "The request came from another site")
    session.expire_all()
    assert (is_on(session, SHOP), review.state, log()) == (True, WAITING, [])
    assert client.post(path).status_code == 200  # the same request of the own site


# The list


# @scenario repository-settings :: List with a repository that is off
def test_the_list_of_repositories(client, repositories, session, clock, reviewer):  # noqa: F811
    session.add_all([Repository(name=OLD, installed_at=clock()),
                     Repository(name="acme/both", is_on=False, installed_at=clock()),
                     Repository(name="acme/gone", installed_at=clock(), removed_at=clock())])
    session.commit()
    reviewer.settings(skip_repos=["old", "acme/bot*"])
    assert switch(client, API, "off").status_code == 200
    assert result(client.get(REPOSITORIES)) == (200, [
        {"name": API, "is_on": False, "turned_off_by": "team_lead", "own_rules": 0},
        {"name": "acme/both", "is_on": False, "turned_off_by": "server_file", "own_rules": 0},
        {"name": OLD, "is_on": False, "turned_off_by": "server_file", "own_rules": 0},
        {"name": SHOP, "is_on": True, "turned_off_by": None, "own_rules": 0}])


def test_the_number_of_own_rules(client, repositories, reviewer):  # noqa: F811
    def own_rules():
        return {entry["name"]: entry["own_rules"] for entry in client.get(REPOSITORIES).json()}

    client.patch(COMMON, json={"set": {"max_findings": 8, "language": "German"}})  # not of one repository
    assert own_rules() == {SHOP: 0, API: 0}
    rules = {"max_findings": 5, "skip_drafts": False, "skip_base_branches": ["^legacy/"]}
    answer = client.patch(OF_SHOP, json={"set": rules})
    assert answer.status_code == 200, answer.text
    assert own_rules() == {SHOP: 3, API: 0}
    assert switch(client, SHOP, "off").json()["own_rules"] == 3
    assert switch(client, SHOP, "on").json()["own_rules"] == 3
    assert client.patch(OF_SHOP, json={"remove": ["max_findings"]}).status_code == 200
    assert own_rules() == {SHOP: 2, API: 0}


# @scenario repository-settings :: No repositories
def test_no_repositories(client):
    assert result(client.get(REPOSITORIES)) == (200, [])


def test_the_list_while_the_reviewer_does_not_answer(client, shop, reviewer):  # noqa: F811
    reviewer.breaks("settings")
    assert result(client.get(REPOSITORIES)) == error(
        502, "The settings of the server were not read: GitHub did not answer")


# The rules of one repository


# @scenario repository-settings :: Set a rule
def test_set_a_rule(client, real, saved, log):
    real.write_repo_file({"max_findings": 8})
    assert result(change(client, OF_SHOP, max_findings=5)) == (200, {"team_values": {"max_findings": 5}})
    assert in_use(client, OF_SHOP)["max_findings"] == (5, "team_repository")
    assert in_use(client, OF_API)["max_findings"] == (10, "config")
    review, _, prompt = real.review(ready=False, comments=[finding(title=f"Problem {n}") for n in range(7)])
    instructions = (real.reviewer.folder / "auto-review" / "INSTRUCTIONS.md").read_text()
    assert "{max_findings}" in instructions and instructions.replace("{max_findings}", "5") in prompt
    assert len(review.findings) == 5
    assert saved() == ({}, {SHOP: {"max_findings": 5}})
    assert log() == [("anna", "The settings were changed: max_findings = 5", SHOP)]


def test_only_its_own_repository_gets_a_rule(client, repositories, reviewer, queue, start_worker):  # noqa: F811
    assert change(client, OF_SHOP, max_findings=5).status_code == 200
    assert change(client, COMMON, max_findings=7).status_code == 200
    reviewer.pull(2, repository=API)
    found = [queue.waiting(1), queue.waiting(2, API)]
    start_worker()
    until(lambda: all(review.state is DONE for review in found), *found)
    given = {call["environment"]["PRBOT_REPO"]: (call["team"]["common"], call["team"]["repository"])
             for call in reviewer.calls("run")}
    assert given == {SHOP: ({"max_findings": 7}, {"max_findings": 5}), API: ({"max_findings": 7}, {})}


# @scenario repository-settings :: Remove a rule
def test_remove_a_rule(client, real, saved, log):
    real.write_repo_file({"language": "Russian"})
    assert change(client, OF_SHOP, language="German").status_code == 200
    assert in_use(client, OF_SHOP)["language"] == ("German", "team_repository")
    assert result(change(client, OF_SHOP, "language")) == (200, {"team_values": {}})
    assert in_use(client, OF_SHOP)["language"] == ("Russian", "repository_file")
    _, _, prompt = real.review()
    assert re.findall("^# Language of the review: (.*)$", prompt, re.M) == ["Russian"]
    assert saved() == ({}, {})
    assert log()[1:] == [("anna", "The settings were changed: language removed", SHOP)]


# @scenario repository-settings :: Value outside the limits
def test_a_value_outside_the_limits(client, shop, saved, log):
    assert change(client, OF_SHOP, max_findings=3).status_code == 200
    answer = change(client, OF_SHOP, language="German", max_findings=21)
    assert result(answer) == error(422, "`max_findings` must be a whole number from 1 to 20", "max_findings")
    assert saved() == ({}, {SHOP: {"max_findings": 3}})
    assert len(log()) == 1


# @scenario repository-settings :: Rules of an unknown repository
def test_the_rules_of_an_unknown_repository(client, repositories, session, clock, saved):
    repositories[1].removed_at = clock()
    session.commit()
    for name in ("acme/other", API, "acme/%00"):
        path = f"{REPOSITORIES}/{name}/settings"
        assert result(change(client, path, max_findings=5)) == error(404, "The repository does not exist")
        assert result(client.get(path)) == error(404, "The repository does not exist")
    assert saved() == ({}, {})


# @scenario repository-settings :: Wrong expression
@pytest.mark.parametrize("path, name", [
    (OF_SHOP, "skip_titles"), (OF_SHOP, "skip_base_branches"), (OF_SHOP, "skip_head_branches"),
    (COMMON, "skip_titles")])
@pytest.mark.parametrize("wrong", ["[", "a{99999999999999999999}"])
def test_a_wrong_expression(client, shop, saved, path, name, wrong):
    assert refused(change(client, path, **{name: ["^release/", wrong]})) == name
    assert saved() == ({}, {})
    assert change(client, path, **{name: ["^release/", r"^\[?wip\b"]}).status_code == 200


# @scenario repository-settings :: Source of a value
def test_the_source_of_each_value(client, real):
    real.configure(server={"quiet_minutes": 3}, repo={"skip_drafts": False, "skip_labels": ["server"]})
    real.write_repo_file({"language": "Russian", "context_files": ["TEAM.md"], "skip_titles": ["file"]})
    assert change(client, COMMON, min_confidence=8, skip_titles=["common"]).status_code == 200
    assert change(client, OF_SHOP, skip_labels=["team"], context_files=["LEAD.md"]).status_code == 200
    answer = client.get(OF_SHOP)
    assert result(answer) == (200, {"settings": {
        name: {"value": value, "source": source, "team_value": team_value, "read_only": name in APPROVAL}
        for name, (value, source, team_value) in {
            "language": ("Russian", "repository_file", None),
            "skip_drafts": (False, "server_repository", None),
            "skip_titles": (["file"], "repository_file", None),
            "skip_base_branches": ([], "config", None),
            "skip_head_branches": ([], "config", None),
            "skip_authors": ([], "config", None),
            "skip_labels": (["server"], "server_repository", ["team"]),
            "diff_ignore": (["*.lock", "package-lock.json", "pnpm-lock.yaml", "*.min.js", "*.min.css", "*.map",
                             "*.snap"], "config", None),
            "context_files": (["LEAD.md"], "team_repository", ["LEAD.md"]),
            "max_findings": (10, "config", None),
            "min_confidence": (8, "team_common", None),
            "quiet_minutes": (3, "server", None),
            **{name: (value, "config", None) for name, value in APPROVAL.items()}}.items()}})


def test_a_file_that_cannot_be_read(client, real):
    """The answer has the values that the next review uses: the ones of the last reading."""
    real.reviewer.bot.github.fail("settings file")
    assert in_use(client, OF_SHOP)["language"] == ("English", "config")


@pytest.mark.parametrize("path", [COMMON, OF_SHOP])
def test_the_settings_while_the_reviewer_does_not_answer(client, shop, reviewer, settings, path):  # noqa: F811
    reviewer.breaks("settings", f"{settings.github_app_key_file} model-token-of-the-test")
    assert result(client.get(path)) == error(502, "The settings of the server were not read: *** ***")
    assert result(change(client, path, max_findings=5)) == (200, {"team_values": {"max_findings": 5}})


# The common settings


# @scenario repository-settings :: Common setting
def test_a_common_setting(client, real, saved, log):
    assert result(change(client, COMMON, min_confidence=8)) == (200, {"team_values": {"min_confidence": 8}})
    for path in (COMMON, OF_SHOP, OF_API):
        assert in_use(client, path)["min_confidence"] == (8, "team_common")
    review, _, _ = real.review(ready=False, comments=[finding(confidence=7, title="Seven"),
                                                      finding(confidence=8, title="Eight")])
    assert {item.title: item.confirmed for item in review.findings} == {"Seven": False, "Eight": True}
    assert saved() == ({"min_confidence": 8}, {})
    assert log() == [("anna", "The common settings were changed: min_confidence = 8", None)]


def test_max_parallel_counts_at_once(client, full_server, queue, reviewer):  # noqa: F811
    """The worker runs already, and only a message wakes it."""
    reviewer.settings()  # the value of the server file: 2
    assert change(client, COMMON, max_parallel=1).status_code == 200
    review = queue.waiting(1)
    full_server.running = full_server.start_worker(pace=Pace(tick=60, beat=0.1, watch=0.05))
    reviewer.wait_for("asked")
    full_server.tick()
    assert review.state is WAITING
    assert change(client, COMMON, max_parallel=2).status_code == 200
    until(lambda: review.state is RUNNING, review)
    assert full_server.place.state is RUNNING


# @scenario repository-settings :: Common number outside the limits
# @scenario repository-settings :: Wrong model or effort
# @scenario repository-settings :: Wrong type of a common setting
@pytest.mark.parametrize("name, good, wrong", [
    ("max_parallel", [1, 10], [11, 0, "5", True, 5.0, None]),
    ("quiet_minutes", [0, 120], ["5", 121, -1, False]),
    ("max_findings", [1, 20], [21, 0]),
    ("min_confidence", [0, 10], [11, -1]),
    ("language", ["R", "x" * 50], ["", "x" * 51, 5, None, "a\0b"]),
    ("model", ["o", "claude-opus-4.5", "m" * 100],
     ["--help", "", "m" * 101, "4opus", "opus\n", "opus 4", "ópus", "opus[1m]", None, 5]),
    ("effort", ["low", "medium", "high", "xhigh", "max"], ["huge", "", "High", None, ["low"]]),
    ("skip_titles", [[], ["^wip"]], ["wip", [5], None, {"a": 1}, ["a\0b"]]),
])
def test_the_limits_of_the_common_settings(client, saved, name, good, wrong):
    for value in good:
        assert result(change(client, COMMON, **{name: value})) == (200, {"team_values": {name: value}})
    for value in wrong:
        assert refused(change(client, COMMON, **{name: value})) == name
        assert saved() == ({name: good[-1]}, {})


@pytest.mark.parametrize("name, good, wrong", [
    ("language", ["R", "x" * 50], ["", "x" * 51, True]),
    ("skip_drafts", [True, False], [0, "true", None]),
    ("skip_titles", [["^wip"]], ["wip", [5]]),
    ("skip_base_branches", [["^old/"]], ["old", [None]]),
    ("skip_head_branches", [["^bot/"]], ["bot", [["a"]]]),
    ("skip_authors", [[], ["ben"]], ["ben", ["ben", 5]]),
    ("skip_labels", [["["]], ["wip", {}]),  # not an expression
    ("diff_ignore", [["*.lock", "[a"]], ["*.lock", None]),
    ("context_files", [["TEAM.md"]], [5, "TEAM.md"]),
    ("max_findings", [1, 20], [0, 21, "5", True]),
    ("min_confidence", [0, 10], [-1, 11, 7.5]),
    ("quiet_minutes", [0, 120], [-1, 121, None]),
])
def test_the_limits_of_the_rules_of_a_repository(client, shop, saved, name, good, wrong):
    for value in good:
        assert result(change(client, OF_SHOP, **{name: value})) == (200, {"team_values": {name: value}})
    for value in wrong:
        assert refused(change(client, OF_SHOP, **{name: value})) == name
        assert saved() == ({}, {SHOP: {name: good[-1]}})


# @scenario repository-settings :: Unknown setting
@pytest.mark.parametrize("path, name", [
    (COMMON, "colour"), (OF_SHOP, "colour"), (COMMON, "skip_drafts"), (COMMON, "skip_repos"), (COMMON, "github_app"),
    (COMMON, "dry_run"), (COMMON, "repos"), (OF_SHOP, "model"), (OF_SHOP, "effort"), (OF_SHOP, "max_parallel"),
    (OF_SHOP, "claude_config_dir"), (OF_SHOP, "is_on")])
def test_a_setting_that_nobody_can_set_here(client, shop, saved, path, name):
    assert refused(change(client, path, max_findings=5, **{name: "red"})) == name
    assert refused(change(client, path, name, max_findings=5)) == name
    assert saved() == ({}, {})


# @scenario repository-settings :: Remove a common value
def test_remove_a_common_value(client, real, saved, log):
    real.configure(common={"model": "sonnet"}, server={"model": "opus"})
    assert change(client, COMMON, model="haiku", effort="low").status_code == 200
    assert in_use(client, COMMON)["model"] == ("haiku", "team_common")
    assert result(change(client, COMMON, "model")) == (200, {"team_values": {"effort": "low"}})
    assert in_use(client, COMMON)["model"] == ("opus", "server")
    review, options, _ = real.review()
    assert (options["--model"], options["--effort"], review.model) == ("opus", "low", "opus")
    assert saved() == ({"effort": "low"}, {})
    assert log() == [("anna", 'The common settings were changed: effort = "low", model = "haiku"', None),
                     ("anna", "The common settings were changed: model removed", None)]


# Changes in general


def test_set_and_remove_in_one_request(client, shop, saved, log):
    assert change(client, OF_SHOP, language="German", max_findings=5).status_code == 200
    answer = change(client, OF_SHOP, "language", "skip_labels", max_findings=5, quiet_minutes=2)
    assert result(answer) == (200, {"team_values": {"max_findings": 5, "quiet_minutes": 2}})
    assert log()[1:] == [("anna", "The settings were changed: quiet_minutes = 2, language removed", SHOP)]
    assert change(client, OF_SHOP).status_code == 200
    assert (saved(), len(log())) == (({}, {SHOP: {"max_findings": 5, "quiet_minutes": 2}}), 2)


@pytest.mark.parametrize("body, field", [
    ({"max_findings": 5}, "max_findings"), ({"set": {"max_findings": 5}, "remove": ["max_findings"]}, "max_findings"),
    ({"set": ["max_findings"]}, "set"), ({"remove": "max_findings"}, "remove"), ({"set": None}, "set")])
def test_a_request_of_a_wrong_form(client, saved, body, field):
    assert change(client, COMMON, max_findings=3).status_code == 200
    answer = client.patch(COMMON, json=body)
    assert (answer.status_code, answer.json()["error"]["field"]) == (422, field)
    assert saved() == ({"max_findings": 3}, {})


@pytest.mark.parametrize("body", [
    b'{"set": {"\\ud800": 1}}', b'{"remove": ["\\ud800"]}', b'{"set": {"language": "\\ud800"}}',
    b'{"set": {"max_findings": NaN}}', b'{"set": {"skip_titles": ["\\ud800"]}}'])
def test_values_that_no_answer_and_no_database_can_hold(client, saved, body):
    answer = client.patch(COMMON, content=body, headers={"Content-Type": "application/json"})
    assert answer.status_code == 422
    assert saved() == ({}, {})


def test_two_changes_at_the_same_time(client, sign_in, shop, saved):
    clients = [client, sign_in("boris")]
    for path in (COMMON, OF_SHOP):
        with ThreadPoolExecutor(2) as pool:
            answers = [pool.submit(change, clients[n % 2], path, *(["language"] if n % 2 else []),
                                   **({} if n % 2 else {"language": "German"}), max_findings=n + 1)
                       for n in range(10)]
        assert [answer.result().status_code for answer in answers] == [200] * 10
    assert 1 <= saved()[0]["max_findings"] <= 10


@pytest.mark.parametrize("path, text, repository", [
    (COMMON, "The common settings were changed", None), (OF_SHOP, "The settings were changed", SHOP)])
def test_the_second_change_waits_for_the_first(client, sign_in, shop, saved, log, engine, path, text, repository):
    """The first change has written its values and stops before its log entry, because the test holds the table of the
    log. The second change must not read the values before the first one ends."""
    boris = sign_in("boris")
    blocked = sa.text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock' "
                      "AND datname = current_database()")
    with ThreadPoolExecutor(2) as pool, engine.connect() as holder, engine.connect() as observer:
        observer = observer.execution_options(isolation_level="AUTOCOMMIT")
        holder.execute(sa.text("LOCK TABLE log IN SHARE MODE"))
        first = pool.submit(change, client, path, language="German", max_findings=5)
        until(lambda: observer.scalar(blocked) == 1)
        second = pool.submit(change, boris, path, "language", max_findings=5, quiet_minutes=2)
        until(lambda: observer.scalar(blocked) == 2)
        holder.rollback()
        assert result(first.result()) == (200, {"team_values": {"language": "German", "max_findings": 5}})
        assert result(second.result()) == (200, {"team_values": {"max_findings": 5, "quiet_minutes": 2}})
    values = {"max_findings": 5, "quiet_minutes": 2}
    assert saved() == ((values, {}) if repository is None else ({}, {repository: values}))
    assert log() == [("anna", f'{text}: language = "German", max_findings = 5', repository),
                     ("boris", f"{text}: quiet_minutes = 2, language removed", repository)]


def test_a_token_in_a_value_is_not_in_the_log(client, log):
    assert change(client, COMMON, language="model-token-of-the-test").status_code == 200
    assert log() == [("anna", 'The common settings were changed: language = "***"', None)]


def test_the_lists_are_the_ones_of_the_reviewer(real):
    """What the server accepts is what the reviewer uses, with the same limits."""
    prbot = real.reviewer.bot.prbot
    assert list(values.COMMON) == list(prbot.TEAM_KEYS)
    assert list(values.OF_REPOSITORY) == list(prbot.REPO_KEYS)
    for rules, kinds in ((values.COMMON, prbot.TEAM_KEYS), (values.OF_REPOSITORY, prbot.REPO_KEYS)):
        for name in kinds.keys() & prbot.LIMITS.keys():
            low, high = prbot.LIMITS[name]
            accepted = [value for value in (low - 1, low, high, high + 1) if rules[name](value) is None]
            assert accepted == [low, high]


# Approval


# @scenario repository-settings :: Change of an approval setting
@pytest.mark.parametrize("path", [COMMON, OF_SHOP])
def test_change_an_approval_setting(client, real, saved, log, path):
    real.configure(server={"approve_max_changed_lines": 40, "approve_others": True})
    for name, value in {"approve_max_changed_lines": 1000, "approve_others": False, "approve_needs_ci": False,
                        "approve_block_sensitive": []}.items():
        assert refused(change(client, path, max_findings=5, **{name: value})) == name
        assert refused(change(client, path, name)) == name
    assert (saved(), log()) == (({}, {}), [])
    found = in_use(client, path)
    assert {name: found[name] for name in APPROVAL} == {
        "approve_max_changed_lines": (40, "server"), "approve_others": (True, "server"),
        "approve_needs_ci": (True, "config"),
        "approve_block_sensitive": (["Migrations", "Dependencies", "CI and deployment"], "config")}


# @scenario repository-settings :: Read the approval settings
def test_read_the_approval_settings(client, real, settings):
    key = "/keys/of-the-server-file.pem"
    real.configure(server={"old_app": {"app_id": 7, "key": key}, "approve_others": True})
    assert change(client, COMMON, language="German").status_code == 200
    answer = client.get(COMMON)
    assert result(answer) == (200, {"settings": {
        name: {"value": value, "source": source, "team_value": "German" if name == "language" else None,
               "read_only": name in APPROVAL}
        for name, (value, source) in {
            "max_parallel": (2, "config"), "quiet_minutes": (1, "config"), "max_findings": (10, "config"),
            "min_confidence": (7, "config"), "language": ("German", "team_common"), "model": ("opus", "config"),
            "effort": ("high", "config"), "skip_titles": ([r"^\[?wip\b"], "config"),
            **{name: (value, "config") for name, value in APPROVAL.items()},
            "approve_others": (True, "server")}.items()}})
    for path in (COMMON, OF_SHOP):
        text = client.get(path).text
        for private in (key, str(settings.github_app_key_file), "claude_config_dir", *settings.secrets):
            assert private not in text


# Accounts


# @scenario user-access :: Create an account
def test_a_new_team_lead_changes_settings(client, browser, shop, saved, log):
    credentials = {"login": "boris", "password": "twelve-chars"}
    assert len(credentials["password"]) == 12
    assert result(client.post("/api/v1/accounts", json=credentials)) == (
        201, {"login": "boris", "state": "active", "last_sign_in_at": None})
    new = browser()
    assert result(new.post("/api/v1/session", json=credentials)) == (200, {"login": "boris"})
    assert change(new, COMMON, max_findings=5).status_code == 200
    assert change(new, OF_SHOP, language="German").status_code == 200
    assert switch(new, SHOP, "off").status_code == 200
    assert saved() == ({"max_findings": 5}, {SHOP: {"language": "German"}})
    assert log()[1:] == [("boris", "The common settings were changed: max_findings = 5", None),
                         ("boris", 'The settings were changed: language = "German"', SHOP),
                         ("boris", "The repository was turned off", SHOP)]
