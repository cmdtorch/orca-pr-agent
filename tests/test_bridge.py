"""Tests of auto-review/bridge.py: the connection between the server and the reviewer. Its docstring is the contract."""
import contextlib
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from unittest import mock

from tests.support import (ME, REPO, BotCase, Status, Stopped, answer, finding, model_usage, rate_limits, refusal,
                           stop_server, stream)

PENDING = Status("pr-review", "pending", "Review in progress", "")
FAILED = Status("pr-review", "error", "The review failed", "")
CANCELLED = Status("pr-review", "error", "The review was cancelled", "")
LATE = Status("pr-review", "pending",
              "⏳ Late: the subscription limit is used up. Goes on after 31 Dec, 09:00 UTC", "")
FOUND = "2026-01-10T12:00:00Z"
STEPS = ["code ready", "reviewer asked", "reviewer answered", "published"]
REFUSED = {"is_error": True, "api_error_status": 401, "result": "Failed to authenticate. API Error: 401 "
           '{"type":"error","error":{"type":"authentication_error","message":"Invalid bearer token"}}'}


def kinds(messages):
    """The kinds of the messages without the log lines and the statuses, in order; a step has its name."""
    return [m.get("name") or m["event"] for m in messages if m["event"] not in ("log", "status")]


class BridgeCase(BotCase):
    def last(self, *args, **options):
        """The final message of a command."""
        *before, last = self.bot.bridge(*args, **options)
        self.assertFalse([m for m in before if m["event"] in ("result", "error", "stopped")])
        self.assertEqual(self.bot.exit_code, {"result": 0, "error": 1, "stopped": 3}[last["event"]])
        return last

    def run_review(self, number=1, attempt=1, asked=False, **options):
        return self.last("run", number, "--attempt", attempt, *["--asked"] if asked else [], **options)

    @contextlib.contextmanager
    def busy(self):
        """Another process works on the repository, longer than the bridge waits."""
        with (self.bot.data / "lock").open("w") as lock, mock.patch("time.sleep"):
            self.bot.prbot.fcntl.flock(lock, self.bot.prbot.fcntl.LOCK_EX)
            with mock.patch("time.monotonic", side_effect=range(0, 10_000, 10)):
                yield


class ReposTest(BridgeCase):
    def test_repositories_of_the_app(self):
        self.bot.use_app(REPO, "acme/old")
        self.bot.configure(server={"skip_repos": ["*/old"]})
        first = self.last("repos")
        self.assertEqual(first, {"event": "result", "repositories": [
            {"name": REPO, "skipped": False, "since": FOUND}, {"name": "acme/old", "skipped": True, "since": FOUND}]})
        self.bot.clock.advance(3600)
        self.assertEqual(self.last("repos"), first)  # the time when a repository was found stays

    def test_no_repositories(self):
        self.bot.use_app(REPO)
        self.bot.app.repos.clear()
        self.assertEqual(self.last("repos"), {"event": "result", "repositories": []})

    def test_app_cannot_be_asked(self):
        """The server must not take an old list or an empty list for the answer of GitHub."""
        self.bot.use_app(REPO)
        self.last("repos")
        self.bot.app.error = "GitHub is down"
        error = self.last("repos")
        self.assertEqual((error["event"], error["code"], error["text"]), ("error", "failed", "GitHub is down"))

    def test_without_an_app(self):
        self.assertEqual(self.last("repos")["repositories"], [{"name": REPO, "skipped": False, "since": None}])


class SelectTest(BridgeCase):
    def test_open_pull_requests(self):
        self.bot.configure(common={"quiet_minutes": 5})
        pr = self.bot.open_pr(3, title="Add login", author="anna")
        self.bot.open_pr(2, draft=True, author="app/renovate", is_bot=True)
        self.bot.open_pr(1).close()
        self.assertEqual(self.last("select"), {"event": "result", "quiet_minutes": 5, "pull_requests": [
            {"number": 2, "title": "Add a greeting", "author": "app/renovate", "head": self.bot.github.prs[2].head,
             "draft": True, "state": "OPEN", "url": f"https://github.com/{REPO}/pull/2", "created_at": FOUND,
             "merged_at": None, "closed_at": None, "reviewed": None, "skipped": True, "selected": False},
            {"number": 3, "title": "Add login", "author": "anna", "head": pr.head,
             "draft": False, "state": "OPEN", "url": f"https://github.com/{REPO}/pull/3", "created_at": FOUND,
             "merged_at": None, "closed_at": None, "reviewed": None, "skipped": False, "selected": True}]})
        self.assertEqual(self.bot.github.writes, [])

    def test_reviewed_pull_request(self):
        pr = self.bot.open_pr()
        self.run_review()
        old = pr.head
        [item] = self.last("select")["pull_requests"]
        self.assertEqual((item["reviewed"], item["head"], item["skipped"], item["selected"]), (old, old, False, False))
        pr.commit({"app.py": "print('bye')\n"})
        [item] = self.last("select")["pull_requests"]  # the server applies the quiet time
        self.assertEqual((item["reviewed"], item["head"], item["skipped"], item["selected"]), (old, pr.head, False, True))

    def test_one_pull_request(self):
        self.bot.open_pr(1)
        self.bot.open_pr(2, labels=["no-review"])
        [item] = self.last("select", 2)["pull_requests"]
        self.assertEqual((item["number"], item["state"], item["skipped"], item["selected"]), (2, "OPEN", True, False))

    def test_merged_pull_request(self):
        pr = self.bot.open_pr()
        self.bot.clock.advance(60)
        pr.close(merged=True)
        [item] = self.last("select", 1)["pull_requests"]
        self.assertEqual((item["state"], item["created_at"], item["merged_at"], item["closed_at"], item["selected"]),
                         ("MERGED", FOUND, "2026-01-10T12:01:00Z", "2026-01-10T12:01:00Z", False))

    def test_not_a_pull_request(self):
        error = self.last("select", 99)
        self.assertEqual((error["event"], error["code"]), ("error", "not_found"))

    def test_github_does_not_answer(self):
        self.bot.open_pr()
        for args, call in ((["select"], "pr list"), (["select", 1], "pr view")):
            with self.subTest(args=args):
                self.bot.github.fail(call)
                error = self.last(*args)
                self.assertEqual((error["event"], error["code"]), ("error", "failed"))
                self.assertIn("Bad gateway (HTTP 502)", error["text"])

    def test_pull_request_older_than_the_repository(self):
        self.bot.use_app()
        self.bot.open_pr()
        self.bot.clock.advance(60)
        self.assertEqual(self.last("select")["code"], "unknown_repository")  # `repos` saves when it was found
        self.last("repos")
        self.bot.open_pr()
        self.assertEqual([(p["number"], p["selected"]) for p in self.last("select")["pull_requests"]],
                         [(1, False), (2, True)])

    def test_server_says_since_when_it_knows_the_repository(self):
        self.bot.use_app()
        self.bot.open_pr()
        file = self.folder / "team.json"
        os.environ["PRBOT_TEAM_SETTINGS"] = str(file)
        for since, selected in (("2026-01-10T12:00:01Z", False), ("2026-01-10T11:59:59Z", True)):
            file.write_text(json.dumps({"since": since}))
            self.assertIs(self.last("select", 1)["pull_requests"][0]["selected"], selected)


class RunTest(BridgeCase):
    def test_published_review(self):
        self.bot.configure(common={"min_confidence": 7})
        pr = self.bot.open_pr(author="anna")
        self.bot.reviewer.answer = answer(summary="Adds login.", risk="medium", ready=False, comments=[
            finding("minor", title="Typo", confidence=6), finding("critical", category="security", line=1)])
        messages = self.bot.bridge("run", 1, "--attempt", 1)
        self.assertEqual(kinds(messages), ["pull_request", *STEPS[:3], "publishing", "published", "result"])
        self.assertEqual({key: messages[0]["pull_request"][key] for key in ("number", "author", "head", "state")},
                         {"number": 1, "author": "anna", "head": pr.head, "state": "OPEN"})
        [review] = pr.reviews
        self.assertEqual(messages[-1], {
            "event": "result", "outcome": "published", "head": pr.head, "url": review["html_url"],
            "published_at": FOUND, "approved": False, "model": "opus", "verdict": "not ready", "risk": "medium",
            "summary": "Adds login.", "findings": [
                {"severity": "critical", "category": "security", "confidence": 9, "confirmed": True,
                 "title": "Wrong greeting", "text": "The text is wrong.", "file": "app.py", "line": 1},
                {"severity": "minor", "category": "bug", "confidence": 6, "confirmed": False,
                 "title": "Typo", "text": "The text is wrong.", "file": "app.py", "line": 1}]})
        self.assertEqual(self.bot.exit_code, 0)
        self.assertIn({"event": "log", "text": "#1 start", "problem": False}, messages)

    def test_statuses_are_reported_when_they_are_set(self):
        pr = self.bot.open_pr()
        messages = self.bot.bridge("run", 1, "--attempt", 1)
        told = [m.get("name") or m["event"] if m["event"] != "status" else m for m in messages if m["event"] != "log"]
        self.assertEqual(told, [
            "pull_request", "code ready", {"event": "status", "state": "pending", "head": pr.head}, "reviewer asked",
            "reviewer answered", "publishing", "published", {"event": "status", "state": "success", "head": pr.head},
            "result"])
        self.bot.github.fail("set status")  # GitHub did not take it: nothing to tell
        self.assertNotIn("status", [m["event"] for m in self.bot.bridge("run", 1, "--attempt", 1, "--asked")])

    def test_ready_review(self):
        self.bot.open_pr()
        result = self.run_review()
        self.assertEqual((result["outcome"], result["verdict"], result["findings"]), ("published", "ready", []))

    def test_only_the_base_branch_was_merged_in(self):
        pr = self.bot.open_pr()
        url = self.run_review()["url"]
        self.bot.commit({"base.py": "print('base')\n"})
        pr.merge_base()
        messages = self.bot.bridge("run", 1, "--attempt", 1)
        self.assertEqual(kinds(messages), ["pull_request", "code ready", "result"])
        self.assertEqual(messages[-1], {"event": "result", "outcome": "unchanged", "head": pr.head, "url": url,
                                        "note": "Only the base branch was merged in"})
        self.assertEqual(len(pr.reviews), 1)
        asked = self.run_review(asked=True)
        self.assertEqual((asked["outcome"], asked["url"]), ("published", pr.reviews[1]["html_url"]))

    def test_rules_are_checked_at_the_start(self):
        pr = self.bot.open_pr(draft=True)
        self.assertEqual(self.run_review(), {"event": "result", "outcome": "skipped", "head": pr.head})
        self.assertEqual((self.bot.reviewer.calls, self.bot.github.writes), ([], []))
        self.assertEqual(self.run_review(asked=True)["outcome"], "published")

    def test_closed_pull_request(self):
        pr = self.bot.open_pr()
        pr.close()
        for asked in (False, True):
            self.assertEqual(self.run_review(asked=asked), {"event": "result", "outcome": "closed", "head": pr.head})
        self.assertEqual((self.bot.reviewer.calls, self.bot.github.writes), ([], []))

    def test_not_a_pull_request(self):
        error = self.run_review(99, asked=True)
        self.assertEqual((error["event"], error["code"], error["head"]), ("error", "not_found", None))

    def test_dry_run(self):
        self.bot.configure(common={"dry_run": True})
        pr = self.bot.open_pr()
        messages = self.bot.bridge("run", 1, "--attempt", 1)
        self.assertEqual(kinds(messages), ["pull_request", *STEPS[:3], "result"])
        self.assertEqual(messages[-1], {"event": "result", "outcome": "dry_run", "head": pr.head})
        self.assertEqual(self.bot.github.writes, [])

    def test_server_says_stop(self):
        """Nothing of the review is on GitHub, and an earlier approval stays."""
        self.bot.configure(server={"approve_others": True})
        pr = self.bot.open_pr()
        self.run_review()
        self.assertEqual(pr.reviews[0]["state"], "APPROVED")
        pr.commit({"app.py": "print('bye')\n"})
        self.bot.reviewer.answer = answer(ready=False, comments=[finding()])
        messages = self.bot.bridge("run", 1, "--attempt", 3, publish="stop")
        self.assertEqual(kinds(messages), ["pull_request", *STEPS[:3], "publishing", "stopped"])
        self.assertEqual(self.bot.exit_code, 3)
        self.assertEqual((len(pr.reviews), self.bot.github.dismissed, pr.statuses), (1, [], [PENDING]))
        self.assertEqual(self.run_review()["outcome"], "published")

    def test_nothing_is_withdrawn_before_the_answer(self):
        self.bot.open_pr()
        self.run_review()
        self.assertEqual(self.bot.asked_at, ["set status"])


    def test_reactions_are_left_to_the_server(self):
        """The command `signals` sets them. The one of the state before stays until then."""
        pr = self.bot.open_pr()
        self.last("signals", 1, "--reaction", "rocket")
        self.assertEqual(self.run_review()["outcome"], "published")
        self.assertEqual(pr.reactions_of(ME), ["rocket"])
        self.assertEqual(self.bot.github.writes.count("reaction"), 1)


class ErrorTest(BridgeCase):
    def setUp(self):
        super().setUp()
        self.pr = self.bot.open_pr()

    def test_failed_attempt(self):
        self.bot.reviewer.error = "overloaded"
        messages = self.bot.bridge("run", 1, "--attempt", 1)
        self.assertEqual(kinds(messages), ["pull_request", "code ready", "reviewer asked", "error"])
        error = messages[-1]
        self.assertEqual((error["code"], error["head"]), ("failed", self.pr.head))
        self.assertIn("overloaded", error["text"])
        self.assertTrue([m for m in messages if m["event"] == "log" and m["problem"] and "overloaded" in m["text"]])
        self.assertEqual(self.pr.statuses, [PENDING])

    def test_server_decides_about_the_count(self):
        self.bot.reviewer.error = "overloaded"
        self.run_review(attempt=3)
        self.assertEqual(self.pr.statuses, [PENDING, FAILED])

    def test_last_attempt_fails_before_the_pull_request_is_read(self):
        self.bot.reviewer.error = "overloaded"
        self.run_review(attempt=1)
        self.bot.github.fail("pr view", times=1)
        self.assertEqual(self.run_review(attempt=2)["event"], "error")
        self.assertEqual(self.pr.statuses, [PENDING])
        self.bot.github.fail("pr view", times=1)
        error = self.run_review(attempt=3)
        self.assertEqual((error["event"], error["code"], error["head"]), ("error", "failed", self.pr.head))
        self.assertEqual(self.pr.statuses, [PENDING, FAILED])

    def test_last_attempt_fails_after_a_new_commit(self):
        """The new commit has two more attempts, so it gets no error status."""
        old, view = self.pr.head, self.bot.github.view

        def view_and_push(*args):
            seen = view(*args)
            self.bot.github.view = view
            self.pr.commit({"app.py": "print('bye')\n"})
            return seen

        self.bot.github.view = view_and_push
        self.bot.reviewer.error = "overloaded"
        error = self.run_review(attempt=3)
        self.assertNotEqual(self.pr.head, old)
        self.assertEqual((error["head"], self.pr.statuses), (self.pr.head, [PENDING]))
        self.assertNotIn(old, self.bot.github.statuses)

    def test_model_does_not_answer_in_time(self):
        error = subprocess.TimeoutExpired(["claude", "-p", "x" * 5000], 2400)
        with mock.patch.object(self.bot.reviewer, "run", side_effect=error):
            self.assertEqual(self.run_review()["text"], "claude gave no answer in 40 minutes")

    def test_model_refuses_the_sign_in(self):
        for output in (REFUSED, {"is_error": True, "result": "Not logged in · Please run /login"}):
            self.bot.reviewer.output = output
            error = self.run_review()
            self.assertEqual((error["event"], error["code"]), ("error", "model_sign_in"))
            self.assertTrue(error["text"].startswith("The model refused the sign-in: "), error["text"])
            self.assertIn(output["result"][:20], error["text"])

    def test_words_of_the_model_are_no_refused_sign_in(self):
        self.bot.reviewer.output = {"is_error": False, "result": "The route answers 401: not logged in."}
        self.assertEqual(self.run_review()["code"], "failed")

    def test_no_secret_in_the_messages(self):
        self.bot.use_app()
        self.last("repos")
        os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = "model-token"
        token = f"app-token-{len(self.bot.app.tokens) + 1}"
        self.bot.github.fail("pr view", f"bad credentials {token} model-token")
        messages = self.bot.bridge("run", 1, "--attempt", 1)
        self.assertIn(token, self.bot.app.tokens)
        self.assertIn("bad credentials *** ***", messages[-1]["text"])
        self.assertNotIn(token, json.dumps(messages))
        self.assertNotIn("model-token", json.dumps(messages))

    def test_repository_is_busy(self):
        with self.busy():
            error = self.run_review()
        self.assertEqual((error["event"], error["code"]), ("error", "busy"))
        self.assertEqual(self.bot.github.writes, [])


FIVE_HOUR_END, WEEK_END = "2026-01-10T14:00:00Z", "2026-01-15T09:00:00Z"  # as `rate_limits` says


def of(kind, messages):
    return [m for m in messages if m["event"] == kind]


class UsageTest(BridgeCase):
    """The tokens and the limits that the model reports."""

    def setUp(self):
        super().setUp()
        self.pr = self.bot.open_pr()

    def test_tokens_with_the_cache(self):
        self.bot.reviewer.usage = model_usage(read=12_000, wrote=8_000, from_cache=150_000, to_cache=42_000)
        messages = self.bot.bridge("run", 1, "--attempt", 1)
        self.assertEqual(of("tokens", messages), [{"event": "tokens", "tokens": 212_000}])
        self.assertEqual(kinds(messages), ["pull_request", "code ready", "reviewer asked", "tokens", "reviewer answered",
                                           "publishing", "published", "result"])

    def test_tokens_of_several_models(self):
        self.bot.reviewer.usage = model_usage(1, 2, 3, 4) | model_usage(10, 20, 30, 40, model="claude-opus-5-6")
        self.assertEqual(of("tokens", self.bot.bridge("run", 1, "--attempt", 1)), [{"event": "tokens", "tokens": 110}])

    def test_limits_are_rounded_down(self):
        self.bot.reviewer.limits = rate_limits(five_hour=0.429, week=0.63)
        messages = self.bot.bridge("run", 1, "--attempt", 1)
        self.assertEqual(of("limits", messages), [{
            "event": "limits", "five_hour": {"used_percent": 42, "resets_at": FIVE_HOUR_END},
            "week": {"used_percent": 63, "resets_at": WEEK_END}}])
        self.assertEqual(messages[-1]["outcome"], "published")

    def test_percentages(self):
        """0.29 * 100 is 28.999999999999996 for a computer."""
        for share, percent in ((0, 0), (0.29, 29), (0.57, 57), (0.999, 99), (1, 100), (1.04, 100)):
            with self.subTest(share=share):
                self.bot.reviewer.limits = rate_limits(week=share)
                [limits] = of("limits", self.bot.bridge("run", 1, "--attempt", 1, "--asked"))
                self.assertEqual(limits["week"]["used_percent"], percent)

    def test_last_report_counts(self):
        text = stream(None, rate_limits(week=0.4)) + stream({"structured_output": answer()}, rate_limits(week=0.41))
        with mock.patch.object(self.bot.reviewer, "run", return_value=subprocess.CompletedProcess([], 0, text, "")):
            messages = self.bot.bridge("run", 1, "--attempt", 1)
        self.assertEqual([m["week"]["used_percent"] for m in of("limits", messages)], [41])
        self.assertEqual(messages[-1]["outcome"], "published")

    def test_run_that_fails_reports_too(self):
        self.bot.reviewer.limits, self.bot.reviewer.usage = rate_limits(), model_usage()
        self.bot.reviewer.output = {"is_error": True, "result": "The model is overloaded"}
        messages = self.bot.bridge("run", 1, "--attempt", 1)
        self.assertEqual(kinds(messages), ["pull_request", "code ready", "reviewer asked", "limits", "tokens", "error"])
        self.assertEqual((messages[-1]["code"], of("tokens", messages)[0]["tokens"]), ("failed", 3426))
        self.assertEqual(of("limits", messages)[0]["five_hour"], {"used_percent": 32, "resets_at": FIVE_HOUR_END})

    def test_run_without_limits_and_tokens(self):
        messages = self.bot.bridge("run", 1, "--attempt", 1)
        self.assertEqual(kinds(messages), ["pull_request", *STEPS[:3], "publishing", "published", "result"])
        self.assertEqual(messages[-1]["outcome"], "published")

    def test_unknown_forms_do_not_fail_a_review(self):
        nothing = [{"status": "allowed"}, {"unifiedWindows": None},
                   {"unifiedWindows": {"five_hour": 3, "seven_day": {}}},
                   {"unifiedWindows": {"seven_day": {"utilization": "63%", "resetsAt": 1768467600}}}, "allowed"]
        for limits in nothing:
            with self.subTest(limits=limits):
                self.bot.reviewer.limits = limits
                messages = self.bot.bridge("run", 1, "--attempt", 1, "--asked")
                self.assertEqual((of("limits", messages), messages[-1].get("outcome")), ([], "published"))
        self.bot.reviewer.limits = None
        for usage in ({}, [], "many", {"claude-opus-5-6": None}, {"claude-opus-5-6": {"inputTokens": "many"}}):
            with self.subTest(usage=usage):
                self.bot.reviewer.usage = usage
                messages = self.bot.bridge("run", 1, "--attempt", 1, "--asked")
                self.assertEqual((of("tokens", messages), messages[-1].get("outcome")), ([], "published"))

    def test_a_part_of_the_limits_is_known(self):
        self.bot.reviewer.limits = rate_limits(unifiedWindows={"seven_day": {"utilization": 0.63, "resetsAt": "soon"}})
        self.assertEqual(of("limits", self.bot.bridge("run", 1, "--attempt", 1)), [
            {"event": "limits", "five_hour": None, "week": {"used_percent": 63, "resets_at": None}}])

    def test_code_from_the_stream_is_not_in_the_error(self):
        """`claude` ended without a result: its messages hold code of the repository."""
        self.bot.reviewer.error = "killed"
        text = self.run_review()["text"]
        self.assertIn("killed", text)
        self.assertNotIn("I read it.", text)
        cut = subprocess.CompletedProcess([], -9, 'Killed\n{"type": "assistant", "message": "I read it.', "")
        with mock.patch.object(self.bot.reviewer, "run", return_value=cut):
            text = self.run_review()["text"]
        self.assertIn("Killed", text)
        self.assertNotIn("I read it.", text)


class LimitTest(BridgeCase):
    """The model refuses a review because a limit of the subscription is used up."""

    def setUp(self):
        super().setUp()
        self.pr = self.bot.open_pr()

    def refused(self, attempt=1):
        """The limit and its reset time in the error `limit`."""
        error = self.run_review(attempt=attempt)
        self.assertEqual((error["event"], error["code"], error["head"]), ("error", "limit", self.pr.head))
        self.assertTrue(error["text"].startswith("The limit of the subscription is used up: "), error["text"])
        self.assertEqual((self.pr.reviews, self.pr.statuses[-1]), ([], PENDING))
        return error["limit"], error["resets_at"]

    def test_last_report_is_rejected(self):
        self.bot.reviewer.output = {"is_error": True, "result": "Try again later"}
        for kind, end, expected in (("five_hour", 1768053600, ("five_hour", FIVE_HOUR_END)),
                                    ("seven_day", 1768467600, ("week", WEEK_END)),
                                    ("seven_day_opus", 1768467600, (None, WEEK_END)), (None, None, (None, None))):
            with self.subTest(kind=kind):
                self.bot.reviewer.limits = rate_limits(week=0.98, status="rejected", rateLimitType=kind, resetsAt=end)
                self.assertEqual(self.refused(), expected)

    def test_reset_time_of_the_window(self):
        self.bot.reviewer.output = {"is_error": True, "result": "Try again later"}
        self.bot.reviewer.limits = rate_limits(status="rejected", rateLimitType="seven_day", resetsAt=None)
        self.assertEqual(self.refused(), ("week", WEEK_END))

    def test_error_429(self):
        self.bot.reviewer.output = refusal("API Error")
        self.assertEqual(self.refused(), (None, None))
        self.bot.reviewer.limits = rate_limits(five_hour=1.0)  # the window at 100% is the one that refused
        self.assertEqual(self.refused(), ("five_hour", FIVE_HOUR_END))
        self.bot.reviewer.limits = rate_limits(five_hour=1.0, week=1.0)  # the later one
        self.assertEqual(self.refused(), ("week", WEEK_END))

    def test_text_about_the_limit(self):
        for text, name in (("You've hit your limit", None), ("Claude usage limit reached", None),
                           ("You've hit your session limit", "five_hour"), ("5-hour limit reached", "five_hour"),
                           ("You've hit your weekly limit", "week"), ("You're out of extra usage", None)):
            with self.subTest(text=text):
                self.bot.reviewer.output = refusal(text, api_error_status=None)
                self.assertEqual(self.refused(), (name, None))

    def test_text_names_a_window_of_the_report(self):
        self.bot.reviewer.output = refusal("You've hit your weekly limit", api_error_status=None)
        self.bot.reviewer.limits = rate_limits(week=0.98)
        self.assertEqual(self.refused(), ("week", WEEK_END))

    def test_refusal_without_a_result(self):
        self.bot.reviewer.error = "You've hit your weekly limit"
        self.assertEqual(self.refused(), ("week", None))

    def test_no_answer_in_time_after_a_rejected_report(self):
        report = stream(None, rate_limits(status="rejected", rateLimitType="seven_day", resetsAt=1768467600))
        error = subprocess.TimeoutExpired(["claude", "-p"], 2400, output=report.encode())
        with mock.patch.object(self.bot.reviewer, "run", side_effect=error):
            self.assertEqual(self.refused(), ("week", WEEK_END))

    def test_refused_at_the_third_attempt(self):
        self.bot.reviewer.output = refusal()
        self.refused(attempt=3)
        self.assertEqual(self.pr.statuses, [PENDING])

    def test_answer_at_the_limit_is_a_review(self):
        self.bot.reviewer.limits = rate_limits(week=1.0, status="rejected", rateLimitType="seven_day")
        messages = self.bot.bridge("run", 1, "--attempt", 1)
        self.assertEqual((messages[-1]["event"], messages[-1].get("outcome")), ("result", "published"))
        self.assertEqual(of("limits", messages)[0]["week"], {"used_percent": 100, "resets_at": WEEK_END})

    def test_words_of_the_model_are_no_used_up_limit(self):
        for output in ({"is_error": False, "result": "The route says: usage limit reached."},
                       {"is_error": True, "result": "Context limit reached"}):
            self.bot.reviewer.output = output
            self.assertEqual(self.run_review()["code"], "failed")

    def test_refused_sign_in_is_no_used_up_limit(self):
        self.bot.reviewer.output, self.bot.reviewer.limits = REFUSED, rate_limits()
        self.assertEqual(self.run_review()["code"], "model_sign_in")


class LimitsCommandTest(BridgeCase):
    """The question whether the model works again."""

    def setUp(self):
        super().setUp()
        os.environ.pop("PRBOT_REPO")
        self.bot.use_app()
        self.bot.configure(dashboard={"model": "sonnet"})

    def test_model_answers(self):
        self.bot.reviewer.limits, self.bot.reviewer.usage = rate_limits(week=0.4), model_usage()
        messages = self.bot.bridge("limits")
        self.assertEqual(messages, [{
            "event": "result", "answered": True, "five_hour": {"used_percent": 32, "resets_at": FIVE_HOUR_END},
            "week": {"used_percent": 40, "resets_at": WEEK_END}, "limit": None, "resets_at": None}])
        self.assertEqual(self.bot.exit_code, 0)
        [call] = self.bot.reviewer.calls
        self.assertEqual((call.args[call.args.index("--model") + 1], call.args[call.args.index("--tools") + 1]),
                         ("sonnet", ""))
        self.assertNotIn("--allowedTools", call.args)
        self.assertEqual((self.bot.github.calls, self.bot.app.tokens), ([], []))  # GitHub is not asked

    def test_model_answers_without_a_report(self):
        self.assertEqual(self.last("limits"), {"event": "result", "answered": True, "five_hour": None, "week": None,
                                               "limit": None, "resets_at": None})

    def test_model_refuses(self):
        self.bot.reviewer.output = refusal()
        self.bot.reviewer.limits = rate_limits(week=1.0, status="rejected", rateLimitType="seven_day",
                                               resetsAt=1768467600)
        self.assertEqual(self.last("limits"), {
            "event": "result", "answered": False, "five_hour": {"used_percent": 32, "resets_at": FIVE_HOUR_END},
            "week": {"used_percent": 100, "resets_at": WEEK_END}, "limit": "week", "resets_at": WEEK_END})

    def test_other_problems_are_errors(self):
        self.bot.reviewer.output = REFUSED
        self.assertEqual(self.last("limits")["code"], "model_sign_in")
        self.bot.reviewer.output = {"is_error": True, "result": "The model is overloaded"}
        error = self.last("limits")
        self.assertEqual((error["event"], error["code"]), ("error", "failed"))
        self.assertIn("overloaded", error["text"])


class InterruptedCase(BridgeCase):
    def setUp(self):
        super().setUp()
        self.pr = self.bot.open_pr()
        self.bot.reviewer.answer = answer(ready=False, comments=[finding("major")])

    def stopped_after(self, call, *args):
        self.bot.github.stop_after(call)
        with self.assertRaises(Stopped):
            self.bot.bridge(*args)

    def assert_one_review(self, result, count=1):
        """The result is the last review of GitHub, and the commit has its final status."""
        self.assertEqual(len(self.pr.reviews), count)
        url = self.pr.reviews[-1]["html_url"]
        self.assertEqual({key: result.get(key) for key in ("event", "outcome", "url", "head", "verdict", "published_at")},
                         {"event": "result", "outcome": "published", "url": url, "head": self.pr.head,
                          "verdict": "not ready", "published_at": FOUND})
        self.assertEqual([f["title"] for f in result["findings"]], ["Wrong greeting"])
        self.assertEqual(self.pr.statuses[-1], Status("pr-review", "failure", "Not ready: 1 major", url))


class InterruptedTest(InterruptedCase):
    """The process ended between two steps, and the server starts the reviewer again."""

    def test_next_attempt_finds_the_published_review(self):
        for asked in ([], ["--asked"]):
            with self.subTest(asked=asked):
                self.setUp()
                self.stopped_after("publish", "run", 1, "--attempt", 1, *asked)
                self.pr.close(merged=True)  # the review is there all the same
                self.assert_one_review(self.run_review(attempt=2, asked=bool(asked)))

    def test_result_was_lost_after_the_end_of_the_run(self):
        for asked in ([], ["--asked"]):
            with self.subTest(asked=asked):
                self.setUp()
                self.bot.bridge("run", 1, "--attempt", 1, *asked)  # nobody read the messages
                self.assert_one_review(self.run_review(attempt=2, asked=bool(asked)))

    # @scenario repeat-review :: Bot stopped after publishing
    def test_recover_a_published_review(self):
        self.stopped_after("publish", "run", 1, "--attempt", 3)
        self.assertEqual(self.pr.statuses, [PENDING])
        self.assert_one_review(self.last("recover", 1))
        self.assert_one_review(self.last("recover", 1))  # asked again: the same answer

    def test_recover_without_a_published_review(self):
        self.stopped_after("set status", "run", 1, "--attempt", 3)
        self.assertEqual(self.last("recover", 1), {"event": "result", "outcome": "none", "head": self.pr.head})

    def test_recover_does_not_take_an_older_review(self):
        self.run_review()
        self.stopped_after("set status", "run", 1, "--attempt", 3, "--asked")
        self.assertEqual(self.last("recover", 1)["outcome"], "published")  # of the attempts before the third one
        self.run_review(asked=True)
        self.stopped_after("set status", "run", 1, "--attempt", 1, "--asked")
        self.assertEqual(self.last("recover", 1), {"event": "result", "outcome": "none", "head": self.pr.head})

    def test_recover_of_an_unknown_pull_request(self):
        self.assertEqual(self.last("recover", 1), {"event": "result", "outcome": "none", "head": None})

    # @scenario repeat-review :: Review of an unchanged pull request on request
    def test_failed_publishing_of_a_second_review_of_a_commit(self):
        self.run_review()
        self.bot.github.fail("publish", times=1)
        self.assertEqual(self.run_review(asked=True)["event"], "error")
        self.assert_one_review(self.run_review(attempt=2, asked=True), count=2)  # not the first review


class RepeatedReviewTest(InterruptedCase):
    """A team lead repeats the review of a commit that has a review already."""

    def setUp(self):
        super().setUp()
        self.run_review()
        self.assertEqual(len(self.pr.reviews), 1)

    def fail_first_attempt(self, place):
        """The first attempt of the repeated review ends before it read the pull request."""
        self.bot.use_app()  # without an App there is no sign-in that can fail
        self.last("repos")
        code = "failed"
        if place == "pull request":
            self.bot.github.fail("pr view", times=1)
            error = self.run_review(asked=True)
        elif place == "sign-in":
            self.bot.app.error = "GitHub does not answer"
            error = self.run_review(asked=True)
            self.bot.app.error = None
        elif place == "repository not known":
            code, known = "unknown_repository", self.bot.home / "data" / "repos.json"
            before = known.read_text()
            known.unlink()
            error = self.run_review(asked=True)
            known.write_text(before)
        else:
            code = "busy"
            with self.busy():
                error = self.run_review(asked=True)
        self.assertEqual((error["event"], error["code"]), ("error", code))

    PLACES = ["pull request", "sign-in", "repository not known", "busy"]

    # @scenario repeat-review :: Review of an unchanged pull request on request
    def test_first_attempt_fails_before_the_pull_request_is_read(self):
        for place in self.PLACES:
            with self.subTest(place=place):
                self.setUp()
                self.fail_first_attempt(place)
                self.assert_one_review(self.run_review(attempt=2, asked=True), count=2)  # not the first review
                self.assertEqual(len(self.bot.reviewer.calls), 2)
                self.assert_one_review(self.last("recover", 1), count=2)

    def test_recover_after_such_a_first_attempt(self):
        for place in self.PLACES:
            with self.subTest(place=place):
                self.setUp()
                self.fail_first_attempt(place)
                self.assertEqual(self.last("recover", 1),
                                 {"event": "result", "outcome": "none", "head": self.pr.head})
                self.assertEqual(len(self.pr.reviews), 1)

    # @scenario repeat-review :: Bot stopped after publishing
    def test_first_attempt_is_interrupted_after_its_publishing(self):
        for command in (["run", 1, "--attempt", 2, "--asked"], ["recover", 1]):
            with self.subTest(command=command):
                self.setUp()
                self.stopped_after("publish", "run", 1, "--attempt", 1, "--asked")
                self.assert_one_review(self.last(*command), count=2)
                self.assertEqual(len(self.bot.reviewer.calls), 2)  # the reviewer was not asked once more

    def test_result_of_the_first_attempt_was_lost(self):
        for command in (["run", 1, "--attempt", 2, "--asked"], ["recover", 1]):
            with self.subTest(command=command):
                self.setUp()
                self.bot.bridge("run", 1, "--attempt", 1, "--asked")  # nobody read the messages
                self.assert_one_review(self.last(*command), count=2)
                self.assertEqual(len(self.bot.reviewer.calls), 2)


class StatusTest(BridgeCase):
    def setUp(self):
        super().setUp()
        self.pr = self.bot.open_pr()

    def fail_once(self):
        self.bot.reviewer.error = "overloaded"
        self.run_review()
        self.assertEqual(self.pr.statuses, [PENDING])

    def test_pending_status_becomes_error(self):
        self.fail_once()
        self.assertEqual(self.last("status", 1, "error", "The review was cancelled"),
                         {"event": "result", "head": self.pr.head, "before": "pending", "set": True})
        self.assertEqual(self.pr.statuses, [PENDING, CANCELLED])

    def test_status_of_an_older_commit(self):
        self.fail_once()
        old = self.pr.head
        self.pr.commit({"app.py": "print('bye')\n"})
        self.last("status", 1, "error", "The review was cancelled", "--head", old)
        self.assertEqual((self.bot.github.statuses[old], self.pr.statuses), ([PENDING, CANCELLED], []))

    def test_final_status_stays(self):
        self.bot.reviewer.answer = answer(ready=False)
        self.run_review()
        before = list(self.pr.statuses)
        self.assertEqual(self.last("status", 1, "error", "The review was cancelled"),
                         {"event": "result", "head": self.pr.head, "before": "failure", "set": False})
        self.assertEqual(self.pr.statuses, before)

    def test_commit_without_a_status(self):
        head = self.pr.head
        self.pr.foreign_status("ci/build", "pending")
        self.assertEqual(self.last("status", 1, "error", "The review was cancelled", "--head", head),
                         {"event": "result", "head": head, "before": None, "set": False})
        self.assertEqual(self.pr.statuses, [])
        self.assertTrue(self.last("status", 1, "error", "The review failed", "--head", head, "--always")["set"])
        self.assertEqual(self.pr.statuses, [FAILED])

    def test_late_status_of_a_waiting_commit(self):
        head = self.pr.head
        self.assertEqual(self.last("status", 1, "pending", LATE.text, "--head", head),
                         {"event": "result", "head": head, "before": None, "set": True})
        self.assertEqual(self.pr.statuses, [LATE])
        self.assertEqual(self.last("status", 1, "error", "The review was cancelled", "--head", head),
                         {"event": "result", "head": head, "before": "pending", "set": True})
        self.assertEqual(self.pr.statuses, [LATE, CANCELLED])

    def test_late_status_replaces_a_final_one(self):
        """A repeated review waits."""
        self.bot.reviewer.answer = answer(ready=False)
        self.run_review()
        messages = self.bot.bridge("status", 1, "pending", LATE.text, "--head", self.pr.head)
        self.assertEqual(messages, [{"event": "status", "state": "pending", "head": self.pr.head},
                                    {"event": "result", "head": self.pr.head, "before": "failure", "set": True}])
        self.assertEqual(self.pr.statuses[-1], LATE)

    def test_late_status_in_a_dry_run(self):
        self.bot.configure(common={"dry_run": True})
        self.assertEqual(self.last("status", 1, "pending", LATE.text, "--head", self.pr.head),
                         {"event": "result", "head": self.pr.head, "before": None, "set": False})
        self.assertEqual(self.bot.github.writes, [])

    def test_status_switched_off(self):
        self.bot.configure(common={"status_check": ""})
        self.assertEqual(self.last("status", 1, "error", "x", "--head", self.pr.head, "--always"),
                         {"event": "result", "head": self.pr.head, "before": None, "set": False})
        self.assertEqual(self.bot.github.writes, [])

    def test_status_cannot_be_set(self):
        self.fail_once()
        self.bot.github.fail("set status")
        error = self.last("status", 1, "error", "The review was cancelled")
        self.assertEqual((error["event"], error["code"]), ("error", "failed"))
        self.assertIn("Bad gateway", error["text"])


class SettingsCommandTest(BridgeCase):
    def setUp(self):
        super().setUp()
        self.bot.configure(common={"language": "English", "max_findings": 10, "min_confidence": 7, "quiet_minutes": 1},
                           server={"model": "opus", "skip_drafts": False, "approve_others": True,
                                   "skip_repos": ["*/old"]},
                           repo={"skip_labels": ["later"]}, dashboard={"min_confidence": 8, "quiet_minutes": 9},
                           team={"max_findings": 5, "quiet_minutes": 2})
        self.bot.write_repo_file({"language": "Russian", "max_findings": 3, "quiet_minutes": 3})

    def test_source_of_each_value(self):
        settings = self.last("settings")["settings"]
        self.assertEqual({key: (settings[key]["value"], settings[key]["source"]) for key in (
            "effort", "model", "skip_drafts", "min_confidence", "language", "max_findings", "quiet_minutes",
            "skip_labels", "approve_others")}, {
            "effort": ("high", "config"), "model": ("opus", "server"), "skip_drafts": (False, "server"),
            "min_confidence": (8, "team_common"), "language": ("Russian", "repository_file"),
            "max_findings": (5, "team_repository"), "quiet_minutes": (2, "team_repository"),
            "skip_labels": (["later"], "server_repository"), "approve_others": (True, "server")})

    def test_common_settings(self):
        os.environ.pop("PRBOT_REPO")
        self.bot.use_app()
        settings = self.last("settings")["settings"]
        self.assertEqual((settings["language"], settings["quiet_minutes"]),
                         ({"value": "English", "source": "config"}, {"value": 9, "source": "team_common"}))
        self.assertEqual(settings["skip_labels"]["source"], "config")
        self.assertEqual(self.bot.app.tokens, [])  # GitHub is not asked
        self.assertEqual({key: settings[key] for key in ("max_parallel", "skip_repos", "approve_others",
                                                         "approve_needs_ci", "approve_max_changed_lines")},
                         {"max_parallel": {"value": 2, "source": "config"},
                          "skip_repos": {"value": ["*/old"], "source": "server"},
                          "approve_others": {"value": True, "source": "server"},
                          "approve_needs_ci": {"value": True, "source": "config"},
                          "approve_max_changed_lines": {"value": 500, "source": "config"}})
        self.assertNotIn("app.pem", json.dumps(settings))
        self.assertFalse({"github_app", "claude_config_dir", "repos"} & set(settings))

    def test_github_does_not_answer(self):
        self.last("settings")
        self.bot.use_app()
        self.bot.clock.advance(16 * 60)
        self.bot.app.error = "GitHub is down"
        self.bot.github.fail("settings file")
        self.assertEqual(self.last("settings")["settings"]["language"], {"value": "Russian", "source": "repository_file"})


GH = """#!{python}
import json, socket, sys
with socket.socket(socket.AF_UNIX) as s:
    s.connect({socket!r})
    s.sendall(json.dumps([["gh", *sys.argv[1:]], sys.stdin.read() if "--input" in sys.argv else None]).encode())
    s.shutdown(socket.SHUT_WR)
    text, error = json.load(s.makefile())
sys.stdout.write(text)
sys.stderr.write(error)
sys.exit(bool(error))
"""
CLAUDE = """#!{python}
import json, os, sys, time
sys.stdin.read()
with open({pid!r}, "w") as f:
    f.write(str(os.getpid()))
while not os.path.exists({answer!r}):
    time.sleep(0.05)
print(json.dumps({{"type": "system", "subtype": "init"}}))
print(json.dumps({{"type": "result", **json.load(open({answer!r}))}}))
"""


class ProcessTest(BotCase):
    """bridge.py as a real process with stub programs `gh` and `claude`: the way the server runs it."""

    def setUp(self):
        super().setUp()
        programs = self.folder / "bin"
        programs.mkdir()
        self.pid, self.answer = self.folder / "claude.pid", self.folder / "claude.json"
        address = str(self.folder / "gh.socket")
        for name, text in (("gh", GH), ("claude", CLAUDE)):
            (programs / name).write_text(text.format(python=sys.executable, socket=address, pid=str(self.pid),
                                                     answer=str(self.answer)))
            (programs / name).chmod(0o755)
        self.env = {**os.environ, "PATH": f"{programs}:{os.environ['PATH']}"}
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(address)
        self.server.listen()
        thread = threading.Thread(target=self.serve_gh, daemon=True)
        thread.start()
        self.addCleanup(stop_server, self.server, thread)
        self.pr = self.bot.open_pr()

    def serve_gh(self):
        while True:
            try:
                connection, _ = self.server.accept()
            except OSError:
                return
            with connection, connection.makefile() as asked:
                cmd, stdin = json.load(asked)
                try:
                    out = [self.bot.github.call(tuple(cmd), stdin), ""]
                except (RuntimeError, AssertionError) as e:
                    out = ["", str(e)]
                connection.sendall(json.dumps(out).encode())

    def start(self, *args):
        process = subprocess.Popen([sys.executable, self.bot.home / "bridge.py", *map(str, args)], env=self.env,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                   start_new_session=True)

        def end():
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            for pipe in (process.stdin, process.stdout, process.stderr):
                pipe.close()

        self.addCleanup(end)
        return process

    def read_until(self, process, kind):
        messages = []
        while not messages or kind not in kinds(messages[-1:]):
            line = process.stdout.readline()
            self.assertTrue(line, f"it ended before {kind}: {messages} {process.stderr.read() if not line else ''}")
            messages.append(json.loads(line))
        return messages

    def assert_stopped(self, process):
        """The reviewer said `stopped`, it and `claude` have ended, and GitHub has no review and no final status."""
        messages = [json.loads(line) for line in process.stdout.read().splitlines()]
        self.assertEqual((kinds(messages), process.wait(10)), (["stopped"], 3))
        with self.assertRaises(ProcessLookupError):
            os.kill(int(self.pid.read_text()), 0)
        self.assertEqual((self.pr.reviews, self.pr.statuses), ([], [PENDING]))
        self.assertFalse((self.bot.data / "pr-1").exists())

    def wait_for_claude(self):
        until = time.monotonic() + 20
        while not (self.pid.exists() and self.pid.read_text()):
            self.assertLess(time.monotonic(), until, "claude was not started")
            time.sleep(0.02)

    def test_review_is_published_after_go(self):
        self.answer.write_text(json.dumps({"structured_output": answer(comments=[finding("major")])}))
        process = self.start("run", 1, "--attempt", 1)
        messages = self.read_until(process, "publishing")
        self.assertEqual(kinds(messages), ["pull_request", *STEPS[:3], "publishing"])
        time.sleep(0.3)
        self.assertEqual(self.pr.reviews, [])  # it waits for the answer
        process.stdin.write("go\n")
        process.stdin.flush()
        messages = self.read_until(process, "result")
        self.assertEqual((process.wait(10), kinds(messages)), (0, ["published", "result"]))
        [review] = self.pr.reviews
        self.assertEqual((messages[-1]["url"], messages[-1]["verdict"]), (review["html_url"], "not ready"))
        self.assertEqual(review["user"]["login"], ME)
        self.assertEqual(process.stderr.read(), "")

    def test_stop_before_the_publishing(self):
        self.answer.write_text(json.dumps({"structured_output": answer()}))
        process = self.start("run", 1, "--attempt", 3)
        self.read_until(process, "publishing")
        process.stdin.write("stop\n")
        process.stdin.flush()
        self.assert_stopped(process)

    def test_term_to_the_group_ends_the_reviewer_and_claude(self):
        process = self.start("run", 1, "--attempt", 3)
        self.read_until(process, "reviewer asked")
        self.wait_for_claude()
        os.killpg(process.pid, signal.SIGTERM)
        self.assert_stopped(process)

    def test_end_of_the_server_ends_the_reviewer_and_claude(self):
        process = self.start("run", 1, "--attempt", 1)
        self.read_until(process, "reviewer asked")
        self.wait_for_claude()
        process.stdin.close()
        self.assert_stopped(process)

    def test_model_refuses_the_sign_in(self):
        self.answer.write_text(json.dumps(REFUSED))
        process = self.start("run", 1, "--attempt", 1)
        self.assertEqual(self.read_until(process, "error")[-1]["code"], "model_sign_in")
        self.assertEqual(process.wait(10), 1)

    def test_the_other_commands(self):
        self.answer.write_text(json.dumps({"result": "OK"}))
        for args, kind, code in ((["repos"], "result", 0), (["select"], "result", 0), (["select", 9], "error", 1),
                                 (["recover", 1], "result", 0), (["settings"], "result", 0), (["limits"], "result", 0),
                                 (["status", 1, "error", "x", "--head", self.pr.head], "result", 0)):
            with self.subTest(args=args):
                process = self.start(*args)
                out, err = process.communicate(timeout=30)
                self.assertEqual((process.returncode, json.loads(out)["event"], err), (code, kind, ""))

    def test_wrong_arguments(self):
        process = self.start("run", 1)
        out, err = process.communicate(timeout=30)
        self.assertEqual((process.returncode, out), (2, ""))
        self.assertIn("--attempt", err)

    def test_settings_of_the_server_cannot_be_read(self):
        (self.bot.home / "config.local.json").write_text("no JSON")
        out, _ = self.start("select").communicate(timeout=30)
        self.assertEqual({key: json.loads(out)[key] for key in ("event", "code")}, {"event": "error", "code": "failed"})
