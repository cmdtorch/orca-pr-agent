"""Tests of the specification `pull-request-selection`: which pull requests get an automatic review, and when."""
from tests.support import BotCase

MINUTE = 60
NEW = {"app.py": "print('hello again')\n"}
NEWER = {"app.py": "print('hello once more')\n"}
FOUND = "2026-01-10T12:00:00Z"  # when the bot found the repository
BEFORE, AFTER = "2026-01-10T11:59:00Z", "2026-01-10T12:01:00Z"


class SelectionCase(BotCase):
    def assert_selects(self, *numbers, quiet=0):
        """A new process selects `numbers` in this order; the first quiet time ends in `quiet` seconds (0: none runs)."""
        self.assertEqual(self.bot.waiting(), (list(numbers), quiet))

    def assert_reviewed(self, pr):
        self.assertEqual([review["commit_id"] for review in pr.reviews], [pr.head])

    def reviewed_pr(self):
        """A pull request that the bot reviewed an hour ago."""
        pr = self.bot.open_pr()
        self.bot.command("work")
        self.assert_reviewed(pr)
        self.bot.clock.advance(60 * MINUTE)
        return pr

    def push(self, pr, files, minutes_ago):
        """A new commit that the timer's `tick` saw at once, `minutes_ago` minutes ago."""
        pr.commit(files)
        self.bot.command("tick")
        self.bot.clock.advance(minutes_ago * MINUTE)

    def fail_review(self, pr, times):
        """The review of the last commit fails `times` times."""
        self.bot.reviewer.error = "overloaded"
        before = len(self.bot.reviewer.calls)
        for _ in range(times):
            self.bot.command("work")
        self.assertEqual(len(self.bot.reviewer.calls) - before, times)
        self.assertEqual(pr.reviews, [])


class NewPullRequestTest(SelectionCase):
    # @scenario pull-request-selection :: New pull request
    def test_new_pull_request(self):
        self.bot.configure(common={"quiet_minutes": 5})
        self.bot.open_pr()
        self.assert_selects(1)
        self.bot.command("tick")
        self.assertEqual(self.bot.workers, 1)  # the timer starts the review

    # @scenario pull-request-selection :: Several new pull requests
    def test_several_new_pull_requests(self):
        self.bot.open_pr(7)
        self.bot.open_pr(3)
        self.assert_selects(3, 7)


class DraftTest(SelectionCase):
    # @scenario pull-request-selection :: Draft pull request
    def test_draft_pull_request(self):
        self.bot.open_pr(1, draft=True)  # `skip_drafts` has its default value
        self.bot.command("tick")
        self.assertEqual(self.bot.workers, 0)
        self.bot.open_pr(2)
        self.assert_selects(2)

    # @scenario pull-request-selection :: Draft becomes ready
    def test_draft_becomes_ready(self):
        pr = self.bot.open_pr(draft=True)
        head = pr.head
        self.bot.command("tick")
        self.assert_selects()
        pr.draft = False
        self.assertEqual(pr.head, head)
        self.assert_selects(1)

    # @scenario pull-request-selection :: Drafts allowed
    def test_drafts_allowed(self):
        self.bot.configure(common={"skip_drafts": False})
        self.bot.open_pr(draft=True)
        self.assert_selects(1)


class SkipRuleTest(SelectionCase):
    # @scenario pull-request-selection :: Work in progress title
    def test_work_in_progress_title(self):
        self.bot.open_pr(1, title="WIP: login")
        self.bot.open_pr(2, title="[wip] login")
        self.bot.open_pr(3, title="Wiper blades")
        self.assert_selects(3)

    # @scenario pull-request-selection :: Skip label
    def test_skip_label(self):
        self.bot.open_pr(1, labels=["bug", "no-review"])
        self.bot.open_pr(2, labels=["bug"])
        self.bot.open_pr(3, labels=["no-review-needed", "No-Review"])  # labels are exact names
        self.assert_selects(2, 3)

    # @scenario pull-request-selection :: Bot author
    def test_bot_author(self):
        self.bot.configure(common={"skip_bots": True})
        self.bot.open_pr(1, author="app/renovate", is_bot=True)
        self.bot.open_pr(2, author="renovate", is_bot=False)
        self.assert_selects(2)
        self.bot.configure(common={"skip_bots": False})
        self.assert_selects(1, 2)  # nothing else held the first one back

    # @scenario pull-request-selection :: Listed author
    def test_listed_author(self):
        self.bot.configure(common={"skip_authors": ["mallory"]})
        self.bot.open_pr(1, author="mallory")
        self.bot.open_pr(2, author="alice")
        self.bot.open_pr(3, author="mallory2")  # authors are exact names
        self.assert_selects(2, 3)

    # @scenario pull-request-selection :: Base branch pattern
    def test_base_branch_pattern(self):
        self.bot.configure(common={"skip_base_branches": ["^release/"]})
        self.bot.open_pr(1, base="release/1.2")
        self.bot.open_pr(2, base="main", branch="release/notes")  # the pattern is not for the head branch
        self.assert_selects(2)

    # @scenario pull-request-selection :: Head branch pattern
    def test_head_branch_pattern(self):
        self.bot.configure(common={"skip_head_branches": ["^sync/"]})
        self.bot.open_pr(1, branch="sync/main")
        self.bot.open_pr(2, base="sync/target")  # the pattern is not for the base branch
        self.assert_selects(2)

    # @scenario pull-request-selection :: Wrong pattern
    def test_wrong_pattern(self):
        self.bot.configure(common={"skip_titles": ["[", "^docs"]})
        self.bot.open_pr(1, title="Docs: typo")
        self.bot.open_pr(2, title="Fix login")
        self.assert_selects(2)


class OldPullRequestTest(SelectionCase):
    # @scenario pull-request-selection :: Opened before the repository was found
    def test_opened_before_the_repository_was_found(self):
        self.bot.open_pr(created_at=BEFORE)
        self.assert_selects(1)  # only the time when the repository was found holds it back
        self.bot.configure(since=FOUND)
        self.assert_selects()

    # @scenario pull-request-selection :: Opened after the repository was found
    def test_opened_after_the_repository_was_found(self):
        self.bot.configure(since=FOUND)
        self.bot.open_pr(created_at=AFTER)
        self.assert_selects(1)

    def review_one_of_two_old(self):
        """Pull requests 1 and 2 are old. A person asked for a review of 1. Both get a commit; the quiet time is over."""
        reviewed, never = (self.bot.open_pr(number, created_at=BEFORE) for number in (1, 2))
        self.assert_selects()
        self.assertEqual(self.bot.command("review", 1), 0)
        self.assert_reviewed(reviewed)
        never.commit(NEW)
        self.push(reviewed, NEW, minutes_ago=6)

    # @scenario pull-request-selection :: Old pull request with a review
    def test_old_pull_request_with_a_review(self):
        self.bot.configure(common={"quiet_minutes": 5}, since=FOUND)
        self.review_one_of_two_old()
        self.assert_selects(1)

    def test_reviewed_pull_request_below_the_number_limit(self):
        """The same rule of the requirement for `review_prs_after`; it has no scenario of its own."""
        self.bot.configure(common={"quiet_minutes": 5, "review_prs_after": 10})
        self.review_one_of_two_old()
        self.assert_selects(1)

    # @scenario pull-request-selection :: Number limit
    def test_number_limit(self):
        self.bot.configure(common={"review_prs_after": 10})
        self.bot.open_pr(10)
        self.bot.open_pr(11)
        self.assert_selects(11)


class NewCommitTest(SelectionCase):
    def setUp(self):
        super().setUp()
        self.bot.configure(common={"quiet_minutes": 5})

    # @scenario pull-request-selection :: No new commit
    def test_no_new_commit(self):
        self.reviewed_pr()
        self.bot.command("tick")
        self.bot.clock.advance(6 * MINUTE)  # no quiet time holds it back
        self.assert_selects()

    # @scenario pull-request-selection :: Quiet time is not over
    def test_quiet_time_is_not_over(self):
        self.push(self.reviewed_pr(), NEW, minutes_ago=1)
        self.assert_selects(quiet=4 * MINUTE)

    # @scenario pull-request-selection :: Quiet time is over
    def test_quiet_time_is_over(self):
        self.push(self.reviewed_pr(), NEW, minutes_ago=6)
        self.assert_selects(1)

    # @scenario pull-request-selection :: Another commit in the quiet time
    def test_another_commit_in_the_quiet_time(self):
        pr = self.reviewed_pr()
        self.push(pr, NEW, minutes_ago=6)
        self.push(pr, NEWER, minutes_ago=0)
        self.assert_selects(quiet=5 * MINUTE)


class FailedReviewTest(SelectionCase):
    # @scenario pull-request-selection :: Attempts are left
    def test_attempts_are_left(self):
        self.fail_review(self.bot.open_pr(), times=2)
        self.assert_selects(1)

    # @scenario pull-request-selection :: No attempts are left
    def test_no_attempts_are_left(self):
        self.fail_review(self.bot.open_pr(), times=3)
        self.assert_selects()

    # @scenario pull-request-selection :: New commit after three failures
    def test_new_commit_after_three_failures(self):
        pr = self.bot.open_pr()
        self.fail_review(pr, times=3)
        self.assert_selects()
        pr.commit(NEW)
        self.assert_selects(1)
        self.fail_review(pr, times=2)  # the count started again: the new commit has three attempts too
        self.assert_selects(1)

    # @scenario pull-request-selection :: Repeat after three failures
    def test_repeat_after_three_failures(self):
        pr = self.bot.open_pr()
        self.fail_review(pr, times=3)
        self.assert_selects()
        for attempt in (1, 2, 3):  # the server gives a repeated review a fresh count
            [error] = [m for m in self.bot.bridge("run", 1, "--attempt", attempt, "--asked") if m["event"] == "error"]
            self.assertIn("overloaded", error["text"])
            self.assertEqual(len(self.bot.reviewer.calls), 3 + attempt)
            self.assert_selects(*[1] if attempt < 3 else [])  # another attempt is left only after the first two
        self.assertEqual(pr.reviews, [])


class RequestedReviewTest(SelectionCase):
    # @scenario pull-request-selection :: Requested review of a draft
    def test_requested_review_of_a_draft(self):
        pr = self.bot.open_pr(draft=True, labels=["no-review"])
        self.assert_selects()
        self.assertEqual(self.bot.command("review", 1), 0)
        self.assert_reviewed(pr)
