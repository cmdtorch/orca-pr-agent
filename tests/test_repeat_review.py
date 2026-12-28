"""Tests of the specification `repeat-review`: what the bot does when a pull request changes after its review."""
import json

from tests.support import BotCase, Status, Stopped, answer, finding

MINUTE = 60


def earlier(state, title="Wrong greeting", note="Seen in the code."):
    return {"title": title, "state": state, "note": note}


class RepeatCase(BotCase):
    def setUp(self):
        super().setUp()
        self.bot.configure(common={"quiet_minutes": 1})
        self.rules = (self.bot.home / "RE-REVIEW.md").read_text()

    def first_review(self, **changes):
        """Opens a pull request and reviews it with the answer `answer(**changes)`."""
        self.pr = self.bot.open_pr()
        self.bot.reviewer.answer = answer(**changes)
        self.bot.command("work")
        self.assertEqual([review["commit_id"] for review in self.pr.reviews], [self.pr.head])

    def run_again(self, **changes):
        """The timer sees the new commit, the quiet time passes, and the bot works with `answer(**changes)`."""
        self.bot.reviewer.answer = answer(**changes)
        self.bot.command("tick")
        self.bot.clock.advance(2 * MINUTE)
        self.bot.command("work")

    def push_and_review(self, **changes):
        """Pushes a commit, lets the bot review it, and returns what the reviewer got."""
        self.pr.commit({"bye.py": "print('bye')\n"})
        self.run_again(**changes)
        self.assertEqual(len(self.bot.reviewer.calls), 2)
        self.assertEqual([review["commit_id"] for review in self.pr.reviews][1:], [self.pr.head])
        return self.bot.reviewer.calls[1]

    def comments(self, call):
        """The comments that the reviewer got, by id."""
        return {comment["id"]: comment for comment in json.loads(call.files["comments.json"])}


class HistoryTest(RepeatCase):
    # @scenario repeat-review :: Repeat review
    def test_repeat_review(self):
        self.first_review(comments=[finding("major")])
        call = self.push_and_review()
        self.assertEqual(json.loads(call.files["previous-review.json"])["comments"], [finding("major")])
        self.assertIn("+print('bye')\n", call.files["changes.patch"])
        self.assertNotIn("print('hello')", call.files["changes.patch"])
        self.assertIn(self.rules, call.prompt)

    # @scenario repeat-review :: First review
    def test_first_review(self):
        self.first_review()
        [call] = self.bot.reviewer.calls
        self.assertEqual(list(call.files), ["diff.patch"])
        self.assertNotIn(self.rules, call.prompt)
        self.assertNotIn(self.rules.splitlines()[0], call.prompt)

    # @scenario repeat-review :: Discussion
    def test_discussion(self):
        self.first_review()
        line = self.pr.line_comment("anna", "Why not a constant?")
        reply = self.pr.reply(line, "dev", "It is used once.")
        general = self.pr.comment("boris", "Please merge this week.")
        comments = self.comments(self.push_and_review())
        self.assertEqual({key: (c["user"], c["body"], c.get("reply_to")) for key, c in comments.items()},
                         {line["id"]: ("anna", "Why not a constant?", None),
                          reply["id"]: ("dev", "It is used once.", line["id"]),
                          general["id"]: ("boris", "Please merge this week.", None)})


class ClosedDiscussionTest(RepeatCase):
    def setUp(self):
        """A review with two findings. Each has a reply, and `anna` resolved the discussion of the first."""
        super().setUp()
        self.first_review(comments=[finding("major"), finding("minor", title="No newline")])
        self.closed, self.open = self.pr.line_comments
        self.closed_reply = self.pr.reply(self.closed, "dev", "The text is agreed.")
        self.open_reply = self.pr.reply(self.open, "dev", "I will look.")
        self.pr.resolve(self.closed, "anna")

    # @scenario repeat-review :: Closed discussion
    def test_closed_discussion(self):
        comments = self.comments(self.push_and_review())
        self.assertIn("Wrong greeting", comments[self.closed["id"]]["body"])
        self.assertEqual(comments[self.closed["id"]]["resolved_by"], "anna")
        self.assertEqual(comments[self.closed_reply["id"]]["body"], "The text is agreed.")
        self.assertEqual(comments[self.closed_reply["id"]]["resolved_by"], "anna")

    # @scenario repeat-review :: Open discussion
    def test_open_discussion(self):
        comments = self.comments(self.push_and_review())
        self.assertIn("No newline", comments[self.open["id"]]["body"])
        self.assertIsNone(comments[self.open["id"]]["resolved_by"])
        self.assertIsNone(comments[self.open_reply["id"]]["resolved_by"])

    # @scenario repeat-review :: Closed discussions cannot be read
    def test_closed_discussions_cannot_be_read(self):
        self.bot.github.fail("threads")
        comments = self.comments(self.push_and_review())  # it asserts that the review is published
        self.assertIn("threads", self.bot.github.calls)
        self.assertEqual({key: c["resolved_by"] for key, c in comments.items()},
                         {c["id"]: None for c in (self.closed, self.open, self.closed_reply, self.open_reply)})


class EarlierFindingsTest(RepeatCase):
    # @scenario repeat-review :: Earlier finding is still open
    def test_earlier_finding_is_still_open(self):
        self.first_review(comments=[finding("major")])
        self.push_and_review(ready=True, comments=[], earlier=[earlier("open")])
        review = self.pr.reviews[1]
        self.assertEqual(self.pr.statuses[-1],
                         Status("pr-review", "failure", "Not ready: see the review", review["html_url"]))
        self.assertIn("- Still open: Wrong greeting. Seen in the code.", review["body"].splitlines())

    # @scenario repeat-review :: Earlier findings are settled
    def test_earlier_findings_are_settled(self):
        self.first_review(comments=[finding("major"), finding("minor", title="No newline")])
        self.push_and_review(ready=True, comments=[], earlier=[earlier("fixed"), earlier("answered", "No newline")])
        review = self.pr.reviews[1]
        self.assertEqual(self.pr.statuses[-1],
                         Status("pr-review", "success", "No problems found", review["html_url"]))
        lines = review["body"].splitlines()
        self.assertIn("- Fixed: Wrong greeting. Seen in the code.", lines)
        self.assertIn("- Answered: No newline. Seen in the code.", lines)


class UnchangedTest(RepeatCase):
    # @scenario repeat-review :: Only the base branch was merged in
    def test_only_the_base_branch_was_merged_in(self):
        self.first_review(comments=[finding("major")], ready=False)
        [review], reviewed = self.pr.reviews, self.pr.head
        self.bot.commit({"base.py": "print('base')\n"})
        self.assertNotEqual(self.pr.merge_base(), reviewed)
        self.run_again()
        self.assertEqual(len(self.bot.reviewer.calls), 1)
        self.assertEqual(self.pr.reviews, [review])
        self.assertEqual(self.pr.statuses, [Status("pr-review", "failure", "Not ready: 1 major", review["html_url"])])

    # @scenario repeat-review :: Review of an unchanged pull request on request
    def test_review_of_an_unchanged_pull_request_on_request(self):
        self.first_review()
        self.bot.reviewer.answer = answer(summary="A second look.")
        self.bot.command("review", self.pr.number)
        self.assertEqual(len(self.bot.reviewer.calls), 2)
        self.assertEqual([review["commit_id"] for review in self.pr.reviews], [self.pr.head] * 2)
        self.assertIn("A second look.", self.pr.reviews[1]["body"])


class StoppedTest(RepeatCase):
    # @scenario repeat-review :: Bot stopped after publishing
    def test_bot_stopped_after_publishing(self):
        pr = self.bot.open_pr()
        self.bot.reviewer.answer = answer(comments=[finding("major")], ready=False)
        self.bot.github.stop_after("publish")
        with self.assertRaises(Stopped):
            self.bot.command("work")
        self.assertEqual([status.state for status in pr.statuses], ["pending"])
        self.bot.command("work")
        [review] = pr.reviews
        self.assertEqual(review["commit_id"], pr.head)
        self.assertEqual(len(self.bot.reviewer.calls), 1)
        self.assertEqual(pr.statuses[-1], Status("pr-review", "failure", "Not ready: 1 major", review["html_url"]))


class ApprovalTest(RepeatCase):
    # @scenario repeat-review :: Problem after an approval
    def test_problem_after_an_approval(self):
        self.bot.configure(server={"approve_others": True})
        self.first_review()
        [approval] = self.pr.reviews
        self.assertEqual(approval["state"], "APPROVED")
        self.push_and_review(comments=[finding("major")], ready=False)
        self.assertEqual(self.bot.github.dismissed, [approval["id"]])
        self.assertEqual([review["state"] for review in self.pr.reviews], ["DISMISSED", "COMMENTED"])
