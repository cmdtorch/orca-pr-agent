"""Tests of the specification `review-status`: the commit status `pr-review`."""
import os
from unittest import mock

from tests.support import BotCase, Status, answer, finding

# The settings that decide the status, with the values they have in config.json in these tests.
COMMON = {"status_check": "pr-review", "dry_run": False, "skip_drafts": True, "min_confidence": 7,
          "approve_block_sensitive": ["Migrations"], "approve_max_changed_lines": 500, "approve_needs_ci": True,
          "ci_wait_minutes": 7}
PENDING = Status("pr-review", "pending", "Review in progress", "")
CLEAN = "No problems found"
PERSON = "No problems found; a person must approve"
MINUTE = 60


class StatusCase(BotCase):
    def setUp(self):
        super().setUp()
        self.bot.configure(common=COMMON)

    def assert_verdict(self, pr, state, text):
        """The bot published one review of the last commit, and the commit went from pending to this status with the
        link to the review. Returns the review."""
        [review] = pr.reviews
        self.assertEqual(review["commit_id"], pr.head)
        self.assertEqual(pr.statuses, [PENDING, Status("pr-review", state, text, review["html_url"])])
        return review

    def review(self, state, text, reviewer=None, **pr):
        """Reviews a new pull request, for which the reviewer gives the answer `reviewer`, and checks the status."""
        self.bot.reviewer.answer = reviewer or answer(ready=True)
        pr = self.bot.open_pr(**pr)
        self.bot.command("work")
        return self.assert_verdict(pr, state, text)


class VerdictTest(StatusCase):
    # @scenario review-status :: Review in progress
    def test_review_in_progress(self):
        pr = self.bot.open_pr()
        self.bot.command("work")
        [call] = self.bot.reviewer.calls
        self.assertEqual(call.statuses, {pr.head: [PENDING]})

    # @scenario review-status :: Ready pull request
    def test_ready_pull_request(self):
        self.review("success", CLEAN, answer(ready=True))

    # @scenario review-status :: Pull request with findings
    def test_pull_request_with_findings(self):
        findings = [finding("minor"), finding("critical"), finding("minor", title="Typo")]
        self.review("failure", "Not ready: 1 critical, 2 minor", answer(ready=False, comments=findings))

    # @scenario review-status :: Not ready with no findings
    def test_not_ready_with_no_findings(self):
        self.review("failure", "Not ready: see the review", answer(ready=False, comments=[]))


class FactsTest(StatusCase):
    """The reviewer says ready in each test, so only the fact can make the pull request not ready."""

    # @scenario review-status :: Ready with a finding
    def test_ready_with_a_finding(self):
        self.review("failure", "Not ready: 1 minor", answer(ready=True, comments=[finding("minor")]))

    # @scenario review-status :: Diff not read in full
    def test_diff_not_read_in_full(self):
        self.review("failure", "Not ready: see the review", answer(ready=True, whole_diff_read=False))

    # @scenario review-status :: High risk
    def test_high_risk(self):
        self.review("failure", "Not ready: see the review", answer(ready=True, risk="high"))

    # @scenario review-status :: Finding below the confidence limit
    def test_finding_below_the_confidence_limit(self):
        review = self.review("failure", "Not ready: 1 minor",
                             answer(ready=True, comments=[finding("minor", confidence=6)]))
        self.assertEqual(review["comments"], [])
        _, _, unsure = review["body"].partition("**Not confirmed, please check**\n")
        self.assertRegex(unsure, r"^- `app\.py:1` \*\*.*Wrong greeting\.\*\* The text is wrong\.\n")

    # @scenario review-status :: Finding below the confidence limit
    def test_finding_at_the_confidence_limit(self):
        review = self.review("failure", "Not ready: 1 minor",
                             answer(ready=True, comments=[finding("minor", confidence=7)]))
        self.assertEqual([(c["path"], c["line"]) for c in review["comments"]], [("app.py", 1)])
        self.assertNotIn("Not confirmed", review["body"])


class PersonTest(StatusCase):
    # @scenario review-status :: Sensitive area
    def test_sensitive_area(self):
        self.review("success", PERSON, files={"migrations/0001_users.py": "name = 'users'\n"})

    # @scenario review-status :: Large pull request
    def test_large_pull_request(self):
        self.review("success", PERSON, additions=400, deletions=101)

    # @scenario review-status :: Pull request at the line limit
    def test_pull_request_at_the_line_limit(self):
        self.review("success", CLEAN, additions=400, deletions=100)

    # @scenario review-status :: Failed check
    def test_failed_check(self):
        for kind, result in (("check", "failure"), ("check", "timed_out"), ("check", "cancelled"),
                             ("foreign_status", "failure")):  # GitHub has check runs and commit statuses
            with self.subTest(kind=kind, result=result):
                pr = self.bot.open_pr()
                getattr(pr, kind)("ci/build", result)
                self.bot.command("work")
                self.assert_verdict(pr, "success", PERSON)
                self.assertEqual(self.bot.clock.slept, 0)  # it does not wait for a check that has ended

    # @scenario review-status :: Checks do not finish
    def test_checks_do_not_finish(self):
        for kind, state in (("check", None), ("foreign_status", "pending")):
            with self.subTest(kind=kind):
                before = self.bot.clock.slept
                pr = self.bot.open_pr()
                getattr(pr, kind)("ci/build", state)
                self.bot.command("work")
                self.assert_verdict(pr, "success", PERSON)
                self.assertEqual(self.bot.clock.slept - before, 7 * MINUTE)

    # @scenario review-status :: Checks cannot be read
    def test_checks_cannot_be_read(self):
        for question in ("check-runs", "read status"):  # the bot asks GitHub for both
            with self.subTest(question=question):
                self.bot.github.fail(question)
                self.review("success", PERSON)
                self.bot.github.heal(question)

    # @scenario review-status :: Own status is not a check
    def test_own_status_is_not_a_check(self):
        pr = self.bot.open_pr()
        pr.foreign_status("ci/build", "success")
        self.bot.command("work")
        self.assertEqual(self.bot.github.answers["read status"], {"statuses": [  # it saw its own pending status
            {"context": "ci/build", "state": "success"}, {"context": "pr-review", "state": "pending"}]})
        self.assert_verdict(pr, "success", CLEAN)
        self.assertEqual(self.bot.clock.slept, 0)


class FailedReviewTest(StatusCase):
    def setUp(self):
        super().setUp()
        self.bot.reviewer.error = "overloaded"
        self.pr = self.bot.open_pr()

    def attempt(self, number):
        self.bot.command("work")
        self.assertEqual(len(self.bot.reviewer.calls), number)  # the attempt came as far as the reviewer
        self.assertEqual(self.pr.reviews, [])

    # @scenario review-status :: First attempt fails
    def test_first_attempt_fails(self):
        self.attempt(1)
        self.assertIn("#1 FAILED: ", self.bot.log)
        self.assertEqual(self.pr.statuses, [PENDING])

    # @scenario review-status :: Third attempt fails
    def test_third_attempt_fails(self):
        self.attempt(1)
        self.attempt(2)
        self.assertEqual(self.pr.statuses, [PENDING] * 2)
        self.attempt(3)
        self.assertEqual(self.pr.statuses, [PENDING] * 3 + [Status("pr-review", "error", "The review failed", "")])

    # @scenario review-status :: Failure after a request
    def test_failure_after_a_request(self):
        self.attempt(1)
        self.attempt(2)
        self.bot.bridge("run", 1, "--attempt", 1, "--asked")
        self.assertEqual(len(self.bot.reviewer.calls), 3)
        self.assertEqual(self.pr.statuses, [PENDING] * 3)
        self.bot.bridge("run", 1, "--attempt", 2, "--asked")
        self.assertEqual(self.pr.statuses, [PENDING] * 4)
        self.bot.bridge("run", 1, "--attempt", 3, "--asked")
        self.assertEqual(self.pr.statuses, [PENDING] * 5 + [Status("pr-review", "error", "The review failed", "")])
        self.assertEqual(self.pr.reviews, [])

    def push(self):
        """A new commit whose quiet time is over. Returns the commit before it."""
        old = self.pr.head
        self.pr.commit({"app.py": "print('bye')\n"})
        self.bot.command("tick")
        self.bot.clock.advance(60 * MINUTE)
        return old

    # @scenario review-status :: Third attempt fails
    def test_third_attempt_fails_before_the_new_commit_is_fetched(self):
        self.bot.reviewer.error = None
        self.bot.command("work")
        verdict = list(self.pr.statuses)
        self.assertEqual([s.state for s in verdict], ["pending", "success"])
        old = self.push()
        with mock.patch.dict(os.environ, GIT_ALLOW_PROTOCOL="none"):  # `git fetch` fails
            for _ in range(3):
                self.assertEqual(self.pr.statuses, [])
                self.bot.command("work")
        self.assertEqual(self.pr.statuses, [Status("pr-review", "error", "The review failed", "")])
        self.assertEqual(self.bot.github.statuses[old], verdict)

    # @scenario review-status :: Third attempt fails
    def test_attempts_of_the_old_commit_do_not_count_for_the_new_one(self):
        self.attempt(1)
        self.attempt(2)
        self.bot.reviewer.error = None
        self.bot.command("work")  # the third attempt succeeds
        verdict = list(self.pr.statuses)
        self.assertEqual(verdict[-1].state, "success")
        old = self.push()
        self.bot.github.fail("pr view", times=1)
        self.bot.command("work")
        self.assertIn("Bad gateway", self.bot.log)
        self.assertEqual(self.bot.github.statuses[old], verdict)
        self.assertEqual(self.pr.statuses, [])
        self.bot.command("work")
        self.assertEqual([s.state for s in self.pr.statuses], ["pending", "success"])


class NoStatusTest(StatusCase):
    # @scenario review-status :: Dry run
    def test_dry_run(self):
        self.bot.configure(common={"dry_run": True})
        pr = self.bot.open_pr()
        self.bot.command("work")
        self.assertEqual(len(self.bot.reviewer.calls), 1)
        self.assertIn("#1 dry run, nothing sent", self.bot.log)  # the review came to its end
        self.assertEqual((pr.statuses, pr.reviews, self.bot.github.writes), ([], [], []))

    # @scenario review-status :: Status switched off
    def test_status_switched_off(self):
        self.bot.configure(common={"status_check": ""})
        pr = self.bot.open_pr()
        self.bot.command("work")
        self.assertEqual([review["commit_id"] for review in pr.reviews], [pr.head])
        self.assertEqual(self.bot.github.statuses, {})

    # @scenario review-status :: Skipped pull request
    def test_skipped_pull_request(self):
        pr = self.bot.open_pr(draft=True)
        self.bot.command("work")
        self.assertIn("pr list", self.bot.github.calls)
        self.assertEqual((pr.statuses, self.bot.github.writes), ([], []))
        pr.draft = False  # control: only the draft state kept the status away
        self.bot.command("work")
        self.assert_verdict(pr, "success", CLEAN)
