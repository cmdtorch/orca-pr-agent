"""Tests of the specification `repository-settings`: what `.pr-review.json` of a repository can set."""
from tests.support import ME, REPO, BotCase, Status, answer, finding

# The settings that a repository can set, with the values they have in config.json in these tests.
COMMON = {"language": "English", "skip_drafts": True, "skip_titles": ["^wip"], "skip_base_branches": ["^old/"],
          "skip_head_branches": ["^tmp/"], "skip_authors": ["mallory"], "skip_labels": ["no-review"],
          "diff_ignore": ["*.lock"], "context_files": ["AGENTS.md"], "max_findings": 8, "min_confidence": 6,
          "quiet_minutes": 3}
MINUTE = 60


class SettingsCase(BotCase):
    def setUp(self):
        super().setUp()
        self.bot.configure(common=COMMON)

    def assert_settings(self, **changes):
        """The bot works with the common settings, except `changes`."""
        settings = self.bot.settings()
        self.assertEqual({key: settings.get(key) for key in COMMON}, COMMON | changes)


class SupportTest(BotCase):
    def test_one_review_in_the_temporary_folder(self):
        pr = self.bot.open_pr()
        self.bot.command("work")
        prbot = self.bot.prbot
        for path in (prbot.HOME, prbot.LOCAL, prbot.DATA, prbot.KNOWN, prbot.HISTORY, prbot.Path.home()):
            self.assertTrue(path.is_relative_to(self.folder), path)
        [review] = pr.reviews
        self.assertEqual((review["user"]["login"], review["state"], review["commit_id"]), (ME, "COMMENTED", pr.head))
        self.assertEqual(pr.statuses, [Status("pr-review", "pending", "Review in progress", ""),
                                       Status("pr-review", "success", "No problems found", review["html_url"])])
        self.assertIn("+print('hello')", self.bot.reviewer.calls[0].files["diff.patch"])

    def test_unknown_call_of_gh(self):
        with self.assertRaisesRegex(AssertionError, "unknown call of gh: gh repo delete"):
            self.bot.prbot.run("gh", "repo", "delete", REPO)
        self.assertEqual(self.bot.problems, [f"unknown call of gh: gh repo delete {REPO}"])
        self.bot.problems.clear()


class AcceptedSettingsTest(SettingsCase):
    # @scenario repository-settings :: Accepted settings
    def test_accepted_settings(self):
        ours = {"language": "Russian", "skip_drafts": False, "skip_titles": ["^docs"], "skip_base_branches": ["^rel/"],
                "skip_head_branches": ["^sync/"], "skip_authors": ["trent"], "skip_labels": ["later"],
                "diff_ignore": ["*.svg"], "context_files": ["RULES.md"], "max_findings": 5, "min_confidence": 9,
                "quiet_minutes": 30}
        self.bot.write_repo_file(ours)
        self.bot.open_pr(1, title="Docs: typo")
        self.bot.open_pr(2, title="WIP: login")
        self.assertEqual(self.bot.waiting(), ([2], 0))  # the first process that reads the file uses it at once
        self.assert_settings(**ours)

    # @scenario repository-settings :: Accepted settings
    def test_accepted_settings_in_a_review(self):
        self.bot.write_repo_file({"diff_ignore": ["*.svg"], "context_files": ["RULES.md"], "max_findings": 2})
        self.bot.commit({"RULES.md": "Use short names.\n", "AGENTS.md": "Use long names.\n"})
        pr = self.bot.open_pr(files={"app.py": "print('hello')\n", "deps.lock": "a==1\n", "logo.svg": "<svg/>\n"})
        self.bot.reviewer.answer = answer(comments=[finding(title=title) for title in ("One", "Two", "Three")])
        self.bot.command("work")
        [call] = self.bot.reviewer.calls
        self.assertEqual([line for line in call.files["diff.patch"].splitlines() if line.startswith("+++ ")],
                         ["+++ b/app.py", "+++ b/deps.lock"])
        self.assertIn("Use short names.", call.prompt)
        self.assertNotIn("Use long names.", call.prompt)
        [review] = pr.reviews
        self.assertEqual(len(review["comments"]), 2)

    # @scenario repository-settings :: Settings of the server
    def test_settings_of_the_server(self):
        server = {"approve_others": False, "approve_needs_ci": True, "approve_block_sensitive": ["Migrations"],
                  "approve_max_changed_lines": 400, "status_check": "pr-review", "dry_run": False, "skip_bots": True,
                  "model": "opus", "effort": "high", "max_parallel": 2,
                  "claude_config_dir": str(self.folder / "claude")}
        self.bot.configure(server=server)
        self.bot.write_repo_file({
            "approve_others": True, "approve_needs_ci": False, "approve_block_sensitive": [],
            "approve_max_changed_lines": 0, "status_check": "", "dry_run": True, "skip_bots": False, "model": "haiku",
            "effort": "low", "max_parallel": 9, "github_app": {"app_id": 1, "key": "/tmp/app.pem"},
            "claude_config_dir": "/tmp/claude", "language": "Russian"})
        for process in ("reads the file", "starts with the values read before"):
            with self.subTest(process=process):
                settings = self.bot.settings()
                self.assertEqual({key: settings.get(key) for key in server}, server)
                self.assertNotIn("github_app", settings)  # the server has none
                self.assertIsNone(self.bot.prbot.APP)
                self.assertEqual(settings["language"], "Russian")  # the file was read

    # @scenario repository-settings :: Another repository in the file
    def test_another_repository_in_the_file(self):
        self.bot.write_repo_file({"repo": "acme/other", "language": "Russian"})
        pr = self.bot.open_pr()
        for process in ("reads the file", "starts with the values read before"):
            with self.subTest(process=process):
                settings = self.bot.settings()
                self.assertEqual((settings["repo"], settings["language"]), ("acme/shop", "Russian"))
        self.bot.command("work")  # the stub GitHub knows only acme/shop
        self.assertEqual([review["commit_id"] for review in pr.reviews], [pr.head])


class ValuesTest(SettingsCase):
    # @scenario repository-settings :: Wrong types
    def test_wrong_types(self):
        self.bot.write_repo_file({"max_findings": "5", "quiet_minutes": True, "skip_drafts": 0, "skip_labels": "wip",
                                  "skip_authors": ["trent", 7], "language": "Russian"})
        self.assert_settings(language="Russian")

    # @scenario repository-settings :: File is not an object
    def test_file_is_not_an_object(self):
        self.bot.write_repo_file(["language", "Russian"])
        self.assert_settings()
        self.assertIn("settings file", self.bot.github.calls)

    # @scenario repository-settings :: Numbers above the limits
    def test_numbers_above_the_limits(self):
        self.bot.write_repo_file({"max_findings": 100, "min_confidence": 11, "quiet_minutes": 500})
        self.assert_settings(max_findings=20, min_confidence=10, quiet_minutes=120)

    # @scenario repository-settings :: Numbers below the limits
    def test_numbers_below_the_limits(self):
        self.bot.write_repo_file({"max_findings": 0, "min_confidence": -1, "quiet_minutes": -5})
        self.assert_settings(max_findings=1, min_confidence=0, quiet_minutes=0)


class OrderTest(SettingsCase):
    # @scenario repository-settings :: File against the common places
    def test_file_against_the_common_places(self):
        for place, language in (("common", "English"), ("server", "German"), ("dashboard", "French")):
            self.bot.configure(**{place: {"language": language}})
            self.assertEqual(self.bot.prbot.CFG["language"], language)  # each place wins over the one before
        self.bot.write_repo_file({"language": "Russian"})
        self.assertEqual(self.bot.settings()["language"], "Russian")

    # @scenario repository-settings :: Dashboard against the server settings
    def test_dashboard_against_the_server_settings(self):
        self.bot.configure(server={"language": "German"}, dashboard={"language": "French"})
        self.bot.write_repo_file({"max_findings": 5})
        settings = self.bot.settings()
        self.assertEqual((settings["language"], settings["max_findings"]), ("French", 5))

    # @scenario repository-settings :: Team lead against the file
    def test_team_lead_against_the_file(self):
        self.bot.write_repo_file({"language": "Russian", "max_findings": 5})
        self.assertEqual(self.bot.settings()["language"], "Russian")
        self.bot.configure(dashboard={"language": "French"}, team={"language": "German"})
        settings = self.bot.settings()
        self.assertEqual((settings["language"], settings["max_findings"]), ("German", 5))

    # @scenario repository-settings :: Server settings for one repository
    def test_server_settings_for_one_repository(self):
        self.bot.configure(repo={"language": "Spanish"}, team={"language": "German"})
        self.bot.write_repo_file({"language": "Russian", "max_findings": 5})
        settings = self.bot.settings()
        self.assertEqual((settings["language"], settings["max_findings"]), ("Spanish", 5))


class TeamLeadTest(SettingsCase):
    """The file with the values of the team leads takes only the settings that a team lead can change."""

    def test_settings_that_a_team_lead_cannot_change(self):
        server = {"approve_others": False, "approve_max_changed_lines": 400, "skip_repos": ["acme/old"], "dry_run": False}
        self.bot.configure(server=server | {"model": "opus"})
        wrong = {key: value for key, value in [("approve_others", True), ("approve_max_changed_lines", 0),
                                               ("skip_repos", []), ("dry_run", True), ("repo", "acme/other")]}
        self.bot.configure(dashboard=wrong | {"model": "haiku"}, team=wrong | {"model": "sonnet", "max_findings": 4})
        settings = self.bot.settings()
        self.assertEqual({key: settings[key] for key in server}, server)
        self.assertEqual((settings["repo"], settings["model"], settings["max_findings"]), (REPO, "haiku", 4))

    def test_file_of_the_team_leads_cannot_be_read(self):
        self.bot.configure(dashboard={"language": "French"})
        (self.bot.home / "data" / "team-settings.json").write_text("no JSON")
        with self.assertRaises(ValueError):  # a review with the wrong settings would be worse
            self.bot.load()


class ReadingTest(SettingsCase):
    # @scenario repository-settings :: Pull request changes the file
    def test_pull_request_changes_the_file(self):
        self.bot.write_repo_file({"language": "Russian"})
        pr = self.bot.open_pr(files={".pr-review.json": '{"language": "French"}'})
        self.bot.command("work")
        [call] = self.bot.reviewer.calls
        self.assertIn('+{"language": "French"}', call.files["diff.patch"])
        self.assertEqual([line for line in call.prompt.splitlines() if line.startswith("# Language of the review")],
                         ["# Language of the review: Russian"])
        self.assertEqual([review["commit_id"] for review in pr.reviews], [pr.head])

    def read_then_change(self, new, minutes):
        """The bot reads "Russian", the file changes to `new`, and `minutes` go by."""
        self.bot.write_repo_file({"language": "Russian"})
        self.assert_settings(language="Russian")
        self.bot.write_repo_file(new)
        self.bot.clock.advance(minutes * MINUTE)

    # @scenario repository-settings :: Changed file within 15 minutes
    def test_changed_file_within_15_minutes(self):
        self.read_then_change({"language": "French"}, minutes=14)
        self.assert_settings(language="Russian")

    # @scenario repository-settings :: Changed file after 15 minutes
    def test_changed_file_after_15_minutes(self):
        self.read_then_change({"language": "French"}, minutes=16)
        self.assert_settings(language="French")

    # @scenario repository-settings :: Deleted file
    def test_deleted_file(self):
        self.read_then_change(None, minutes=16)
        self.assert_settings()

    # @scenario repository-settings :: GitHub does not answer
    def test_github_does_not_answer(self):
        self.read_then_change({"language": "French"}, minutes=16)
        self.bot.github.fail("settings file", "gh: Bad gateway (HTTP 502)")
        self.assert_settings(language="Russian")
        self.assertEqual(self.bot.github.calls.count("settings file"), 2)  # it asked again

    # @scenario repository-settings :: File is not JSON
    def test_file_is_not_json(self):
        self.read_then_change("language: French", minutes=16)
        self.assert_settings()
        self.assertIn(".pr-review.json is not JSON: not used", self.bot.log)
