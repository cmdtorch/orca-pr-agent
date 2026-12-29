"""Tests of `bridge.py signals`: the reaction and the comment about a delay on a pull request."""
from tests.support import ME, BotCase

LATE = ("⏳ The review is late: the limit of the Claude subscription is used up. It goes on after Thu 31 Dec, "
        "09:00 UTC.")
LATER = LATE.replace("Thu 31 Dec", "Fri 1 Jan")
BAD_GATEWAY = "Bad gateway (HTTP 502)"


class SignalsCase(BotCase):
    def setUp(self):
        super().setUp()
        self.pr = self.bot.open_pr()

    def signals(self, *args):
        """The only message of the command: it writes nothing to the log."""
        [message] = self.bot.bridge("signals", 1, *args)
        self.assertEqual(self.bot.exit_code, {"result": 0, "error": 1}[message["event"]])
        return message

    def assert_result(self, result, reaction, comment, refused={}, off=()):
        self.assertEqual(result, {"event": "result", "reaction": reaction, "comment": comment, "refused": refused,
                                  "off": list(off)})

    def comments_of_bot(self):
        return [c for c in self.pr.comments if c["user"]["login"] == self.bot.github.login]

    def the_comment(self, text=LATE):
        """The one comment of the bot, as the result gives it. People see only `text`."""
        [comment] = self.comments_of_bot()
        shown, mark = comment["body"].split("\n\n")
        self.assertEqual(shown, text)
        self.assertRegex(mark, r"^<!-- [^<>]+ -->$")
        return {"id": comment["id"], "text": text}


class StubTest(BotCase):
    def test_reactions_and_comments(self):
        pr, gh = self.bot.open_pr(), self.bot.prbot.run
        path = "repos/acme/shop/issues"
        pr.react("anna", "eyes")
        for _ in range(2):  # the second one changes nothing
            gh("gh", "api", "-X", "POST", f"{path}/1/reactions", "-f", "content=eyes")
        self.assertEqual([(r["user"]["login"], r["content"]) for r in pr.reactions], [("anna", "eyes"), (ME, "eyes")])
        gh("gh", "api", "-X", "DELETE", f"{path}/1/reactions/{pr.reactions[1]['id']}")
        self.assertEqual((pr.reactions_of("anna"), pr.reactions_of(ME)), (["eyes"], []))
        gh("gh", "api", "-X", "POST", f"{path}/1/comments", "-f", "body=One")
        number = pr.comments[0]["id"]
        gh("gh", "api", "-X", "PATCH", f"{path}/comments/{number}", "-f", "body=Two")
        self.assertEqual([(c["user"]["login"], c["body"]) for c in pr.comments], [(ME, "Two")])
        gh("gh", "api", "-X", "DELETE", f"{path}/comments/{number}")
        self.assertEqual(pr.comments, [])
        for gone in (f"{path}/comments/{number}", f"{path}/1/reactions/{number}"):
            with self.assertRaisesRegex(RuntimeError, "HTTP 404"):
                gh("gh", "api", "-X", "DELETE", gone)

    def test_pages(self):
        pr = self.bot.open_pr()
        for n in range(3):
            pr.comment("anna", str(n))
        path = "repos/acme/shop/issues/1/comments?per_page=2"
        self.assertEqual(self.bot.prbot.run("gh", "api", path).count('"body"'), 2)
        self.assertEqual(self.bot.prbot.run("gh", "api", "--paginate", path).count('"body"'), 3)


class SignalsTest(SignalsCase):
    def test_state_of_a_review_from_the_queue_to_its_end(self):
        self.assert_result(self.signals("--reaction", "eyes"), "eyes", None)
        self.assertEqual(self.pr.reactions_of(ME), ["eyes"])
        result = self.signals("--reaction", "eyes", "--comment", LATE)
        self.assert_result(result, "eyes", self.the_comment())
        self.assertEqual(self.pr.reactions_of(ME), ["eyes"])
        self.assert_result(self.signals("--reaction", "rocket"), "rocket", None)
        self.assertEqual((self.pr.reactions_of(ME), self.pr.comments), (["rocket"], []))
        self.assert_result(self.signals(), None, None)
        self.assertEqual((self.pr.reactions, self.pr.comments), ([], []))

    def test_second_equal_call_changes_nothing(self):
        for args in (["--reaction", "eyes", "--comment", LATE], ["--reaction", "rocket"], []):
            with self.subTest(args=args):
                first = self.signals(*args)
                self.bot.github.writes.clear()
                self.assertEqual(self.signals(*args), first)
                self.assertEqual(self.bot.github.writes, [])

    def test_new_time_changes_the_same_comment(self):
        first = self.signals("--comment", LATE)["comment"]
        result = self.signals("--comment", LATER)
        self.assert_result(result, None, self.the_comment(LATER))
        self.assertEqual(result["comment"]["id"], first["id"])

    def test_comment_whose_number_was_not_saved_is_found(self):
        """Also behind the first page of the comments. Two comments of a lost answer become one."""
        for n in range(120):
            self.pr.comment("anna", f"Note {n}")
        self.signals("--comment", LATE)
        body = self.comments_of_bot()[0]["body"]
        self.pr.comment(ME, body)
        self.assert_result(self.signals("--comment", LATE), None, self.the_comment())
        self.signals()
        self.assertEqual((self.comments_of_bot(), len(self.pr.comments)), ([], 120))

    def test_other_comments_stay(self):
        self.signals("--comment", LATE)
        body = self.comments_of_bot()[0]["body"]
        self.pr.comment("anna", body)  # a person copied it
        self.pr.comment(ME, "Something else of the bot")
        self.signals()
        self.assertEqual([(c["user"]["login"], c["body"]) for c in self.pr.comments],
                         [("anna", body), (ME, "Something else of the bot")])

    def test_deleted_comment_is_no_problem(self):
        self.signals("--reaction", "eyes", "--comment", LATE)
        self.pr.comments.clear()
        self.assert_result(self.signals("--reaction", "rocket"), "rocket", None)

    def test_deleted_between_the_reading_and_the_deletion(self):
        self.signals("--reaction", "eyes", "--comment", LATE)
        for name in ("delete comment", "delete reaction"):
            self.bot.github.fail(name, "gh: Not Found (HTTP 404)")
        self.assert_result(self.signals("--reaction", "rocket"), "rocket", None)

    def test_reaction_of_a_person_stays(self):
        self.pr.react("anna", "eyes")
        self.pr.react("anna", "rocket")
        self.signals("--reaction", "eyes")
        self.assertEqual(self.pr.reactions_of(ME), ["eyes"])
        self.signals("--reaction", "rocket")
        self.signals()
        self.assertEqual((self.pr.reactions_of("anna"), self.pr.reactions_of(ME)), (["eyes", "rocket"], []))

    def test_other_reaction_of_the_same_login_stays(self):
        """Without an App the bot has the login of a person."""
        self.pr.react(ME, "heart")
        self.signals("--reaction", "eyes")
        self.signals()
        self.assertEqual(self.pr.reactions_of(ME), ["heart"])

    def test_work_as_the_app(self):
        self.bot.use_app()
        self.pr.react(ME, "eyes")  # a person whose login is the name of the App
        result = self.signals("--reaction", "eyes", "--comment", LATE)
        self.assert_result(result, "eyes", self.the_comment())
        self.assertEqual(self.pr.reactions_of(f"{ME}[bot]"), ["eyes"])
        self.signals()
        self.assertEqual((self.pr.reactions_of(f"{ME}[bot]"), self.pr.reactions_of(ME)), ([], ["eyes"]))
        self.assertEqual(self.pr.comments, [])

    def test_works_while_a_review_runs(self):
        with (self.bot.data / "lock").open("w") as lock:
            self.bot.prbot.fcntl.flock(lock, self.bot.prbot.fcntl.LOCK_EX)
            self.assert_result(self.signals("--reaction", "rocket"), "rocket", None)


class RefusedTest(SignalsCase):
    """GitHub refuses a part: the other part is done, and the result says what is there now."""

    def assert_refused(self, result, reaction, comment, *parts):
        self.assert_result(result, reaction, comment, {part: result["refused"].get(part) for part in parts})
        for part in parts:
            self.assertIn(BAD_GATEWAY, result["refused"][part])

    def test_new_reaction(self):
        self.signals("--reaction", "eyes", "--comment", LATE)
        self.bot.github.fail("reaction")
        self.assert_refused(self.signals("--reaction", "rocket"), None, None, "reaction")
        self.assertEqual((self.pr.reactions, self.pr.comments), ([], []))
        self.bot.github.heal("reaction")
        self.assert_result(self.signals("--reaction", "rocket"), "rocket", None)

    def test_deletion_of_the_reaction(self):
        """There are never two."""
        self.signals("--reaction", "eyes")
        self.bot.github.fail("delete reaction")
        self.assert_refused(self.signals("--reaction", "rocket"), "eyes", None, "reaction")
        self.assertEqual(self.pr.reactions_of(ME), ["eyes"])

    def test_new_comment(self):
        self.bot.github.fail("comment")
        self.assert_refused(self.signals("--reaction", "eyes", "--comment", LATE), "eyes", None, "comment")
        self.assertEqual(self.pr.reactions_of(ME), ["eyes"])

    def test_change_of_the_comment(self):
        self.signals("--comment", LATE)
        self.bot.github.fail("change comment")
        self.assert_refused(self.signals("--comment", LATER), None, self.the_comment(LATE), "comment")

    def test_deletion_of_the_comment(self):
        self.signals("--reaction", "eyes", "--comment", LATE)
        self.bot.github.fail("delete comment")
        self.assert_refused(self.signals("--reaction", "rocket"), "rocket", self.the_comment(), "comment")
        self.bot.github.heal("delete comment")
        self.assert_result(self.signals("--reaction", "rocket"), "rocket", None)
        self.assertEqual(self.pr.comments, [])

    def test_state_cannot_be_read(self):
        """A part that is not known is not in the result, which is not the same as nothing there."""
        self.signals("--reaction", "eyes", "--comment", LATE)
        self.bot.github.writes.clear()
        self.bot.github.fail("reactions")
        self.bot.github.fail("comments")
        result = self.signals("--reaction", "rocket")
        self.assertEqual((set(result), result["off"]), ({"event", "refused", "off"}, []))
        self.assertEqual(set(result["refused"]), {"reaction", "comment"})
        self.assertEqual(self.bot.github.writes, [])

    def test_no_sign_in(self):
        self.bot.use_app()
        self.bot.app.error = "GitHub is down"
        self.assertEqual(self.signals("--reaction", "eyes"),
                         {"event": "error", "code": "failed", "text": "GitHub is down"})


class SwitchedOffTest(SignalsCase):
    # @scenario review-signals :: Signals in a dry run
    def test_dry_run(self):
        self.bot.configure(common={"dry_run": True})
        self.assert_result(self.signals("--reaction", "eyes", "--comment", LATE), None, None,
                           off=["reaction", "comment"])
        self.assertEqual((self.pr.reactions, self.pr.comments, self.bot.github.writes), ([], [], []))

    # @scenario review-signals :: Reactions switched off
    def test_reactions_switched_off(self):
        self.bot.configure(common={"reaction": ""})
        result = self.signals("--reaction", "eyes", "--comment", LATE)
        self.assert_result(result, None, self.the_comment(), off=["reaction"])
        self.assertEqual((self.pr.reactions, self.bot.github.writes), ([], ["comment"]))

    def test_reaction_from_before_goes_away(self):
        self.signals("--reaction", "eyes")
        self.bot.configure(common={"reaction": ""})
        self.assert_result(self.signals("--reaction", "eyes"), None, None, off=["reaction"])
        self.assertEqual(self.pr.reactions, [])

    def test_every_other_value_switches_both_on(self):
        self.bot.configure(common={"reaction": "heart"})
        for wanted in ("eyes", "rocket"):
            self.assert_result(self.signals("--reaction", wanted), wanted, None)
            self.assertEqual(self.pr.reactions_of(ME), [wanted])
