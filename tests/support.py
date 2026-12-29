"""Support of the tests: a copy of the bot in a temporary folder, with real git, a stub GitHub and a stub reviewer.

A test class inherits `BotCase` and gets a fresh `self.bot`. `Bot.command` runs a command of prbot.py the way a new
process does: the script is loaded again and its `__main__` part runs. State stays in the files of the temporary folder.
`Bot.bridge` does the same with bridge.py and gives its messages.

The environment variable PRBOT_UNDER_TEST=<path of a prbot.py> makes the tests use that file in place of the
repository's one. Break a rule in a copy and run the tests on it, to see that they fail:
    PRBOT_UNDER_TEST=/tmp/broken.py python3 -m unittest tests/test_x.py
"""
import ast
import calendar
import contextlib
import copy
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import types
import unittest
from collections import namedtuple
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs

SOURCE = Path(__file__).resolve().parent.parent / "auto-review"
REPO = "acme/shop"  # the repository under review
ME = "review-bot"  # the login the bot writes as
START = calendar.timegm((2026, 1, 10, 12, 0, 0))  # the clock of each test starts here
ISO = "%Y-%m-%dT%H:%M:%SZ"

Status = namedtuple("Status", "context state text url")  # url: "" when the status has no link
ReviewerCall = namedtuple("ReviewerCall", "prompt args files statuses")
# files: {name: text} of the files the reviewer got next to `code/`; statuses: {sha: [Status]} at that moment


class Stopped(BaseException):
    """The bot's process ends here (see `GitHub.stop_after`). Not an Exception: the bot must not catch it.
    Limit: the bot's `finally` blocks still run. In a killed process they do not."""


def answer(**changes):
    """An answer of the reviewer: ready and clean, with `changes`."""
    return {"summary": "Adds a greeting.", "risk": "low", "effort": 1, "tests": "yes", "security": "", "specs": [],
            "earlier": [], "comments": [], "notes": "", "whole_diff_read": True, "ready": True,
            "before_merge": ""} | changes


def finding(severity="minor", **changes):
    """One finding for `answer(comments=[...])`. The default place is a line that `Bot.open_pr` adds by default."""
    return {"path": "app.py", "line": 1, "end_line": 1, "severity": severity, "category": "bug",
            "title": "Wrong greeting", "body": "The text is wrong.", "confidence": 9} | changes


def rate_limits(five_hour=0.32, week=0.18, **changes):
    """What a `rate_limit_event` says: a real one of claude 2.1.355, shortened and with other times. `five_hour` and
    `week`: the used share. The windows end on 10 January 2026 at 14:00 and on 15 January at 09:00, in UTC."""
    ends = {"five_hour": 1768053600, "seven_day": 1768467600}
    return {"status": "allowed", "resetsAt": ends["five_hour"], "rateLimitType": "five_hour",
            "overageStatus": "rejected", "overageDisabledReason": "out_of_credits", "isUsingOverage": False,
            "unifiedWindows": {name: {"utilization": used, "resetsAt": ends[name], "status": "allowed"}
                               for name, used in (("five_hour", five_hour), ("seven_day", week))}} | changes


def model_usage(read=2, wrote=4, from_cache=649, to_cache=2771, model="claude-haiku-5-5"):
    """The field `modelUsage` of a result, for one model. The default numbers are real ones."""
    return {model: {"inputTokens": read, "outputTokens": wrote, "cacheReadInputTokens": from_cache,
                    "cacheCreationInputTokens": to_cache, "webSearchRequests": 0, "costUSD": 0.00056289,
                    "contextWindow": 1000000, "maxOutputTokens": 128000}}


def refusal(text="You've hit your weekly limit", **changes):
    """A result of `claude` that a used-up limit refused. Nobody has recorded a real one: the fields are those of other
    errors of the API, and the text is one that the program contains."""
    return {"subtype": "success", "is_error": True, "api_error_status": 429, "result": text, "modelUsage": {}} | changes


def stream(result, limits=None):
    """What `claude --output-format stream-json --verbose` prints: one JSON object on each line. `limits`: what
    `rate_limits` gives, or None when the model reports no limits."""
    return "".join(json.dumps(message) + "\n" for message in [
        {"type": "system", "subtype": "init", "tools": ["Read", "Grep", "Glob"], "model": "claude-haiku-5-5"},
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "I read it."}]}},
        *([{"type": "rate_limit_event", "rate_limit_info": limits}] if limits else []),
        *([{"type": "result", "subtype": "success", "is_error": False, "api_error_status": None} | result]
          if result else []),
        {"type": "system", "subtype": "session_state_changed", "state": "idle"}])


class Clock:
    """The time of the bot. It moves only by `advance` and when the bot sleeps."""

    def __init__(self):
        self.now, self.slept = START, 0

    def time(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds

    def sleep(self, seconds):
        self.now, self.slept = self.now + seconds, self.slept + seconds
        if self.slept > 86400:
            raise AssertionError("the bot waits for ever")

    def gmtime(self, seconds=None):
        return time.gmtime(self.now if seconds is None else seconds)

    def strftime(self, form, moment=None):
        return time.strftime(form, moment or self.gmtime())

    def iso(self):
        return self.strftime(ISO)


class Origin:
    """The repository on GitHub: a real git repository with the default branch `main`."""

    def __init__(self, path, clock):
        self.path, self.clock, self.commits = path, clock, 0
        path.mkdir(parents=True)
        self.git("init", "--quiet", "--initial-branch=main")
        self.commit({"README.md": "# Shop\n"})

    def git(self, *args):
        date = f"{self.clock.now} +0000"
        env = {**os.environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
        p = subprocess.run(["git", "-C", str(self.path), *args], env=env, capture_output=True, text=True)
        if p.returncode:
            raise RuntimeError(f"git {args}: {p.stderr}")
        return p.stdout

    def commit(self, files, branch="main"):
        """Commits `files` ({path: text, or None to delete}) and returns the sha."""
        if self.commits:
            self.git("checkout", "--quiet", branch)
        for name, text in files.items():
            file = self.path / name
            if text is None:
                file.unlink()
            else:
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text)
        self.commits += 1
        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", f"Commit {self.commits}")
        return self.sha("HEAD")

    def sha(self, ref):
        return self.git("rev-parse", ref).strip()

    def has(self, ref):
        return bool(self.git("for-each-ref", ref))


class PullRequest:
    """A pull request. Its attributes can be changed at any time; `additions` and `deletions` override git's numbers."""

    def __init__(self, bot, number, files, title, base, branch, author, is_bot, labels, draft, created_at, additions,
                 deletions):
        self.bot, self.github, self.origin, self.number = bot, bot.github, bot.origin, number
        self.title, self.base, self.branch = title, base, branch or f"feature-{number}"
        self.author, self.is_bot, self.labels, self.draft = author, is_bot, list(labels), draft
        self.created_at, self.additions, self.deletions = created_at or bot.clock.iso(), additions, deletions
        self.state, self.merged_at, self.closed_at = "OPEN", None, None
        self.reviews = []  # as the bot published them: id, user, state, commit_id, body, comments, html_url
        self.line_comments, self.comments, self.reactions = [], [], []  # oldest first
        self.resolved = {}  # {id of the first comment of a discussion: who resolved it}
        if not self.origin.has(f"refs/heads/{base}"):
            self.origin.git("branch", base, "main")
        self.origin.git("branch", self.branch, base)
        self.commit(files)

    @property
    def head(self):
        return self.origin.sha(f"refs/pull/{self.number}/head")

    def commit(self, files):
        """Pushes one commit and returns its sha."""
        self.origin.commit(files, self.branch)
        return self.push()

    def merge_base(self):
        """Merges the base branch into the pull request and returns the sha of the merge commit."""
        self.origin.git("checkout", "--quiet", self.branch)
        self.origin.git("merge", "--quiet", "--no-edit", self.base)
        return self.push()

    def push(self):
        self.origin.git("update-ref", f"refs/pull/{self.number}/head", self.branch)
        return self.head

    def close(self, merged=False):
        """Closes or merges the pull request now."""
        self.state, self.closed_at = "MERGED" if merged else "CLOSED", self.bot.clock.iso()
        self.merged_at = self.closed_at if merged else None

    @property
    def statuses(self):
        """The statuses that the bot set on the last commit, oldest first."""
        return self.github.statuses.get(self.head, [])

    def check(self, name, conclusion=None):
        """A check of the last commit: "success", "failure", ...; None while it runs."""
        self.github.checks.setdefault(self.head, {})[name] = conclusion

    def foreign_status(self, context, state):
        """A status that somebody else sets on the last commit."""
        self.github.foreign.setdefault(self.head, []).append(Status(context, state, "", ""))

    def comment(self, user, text):
        """A general comment."""
        self.comments.append(self.github.new_comment(user, text))
        return self.comments[-1]

    def react(self, user, content):
        """`user` reacts to the pull request: "eyes", "rocket", ... GitHub keeps one of a kind for each user."""
        found = next((r for r in self.reactions if (r["user"]["login"], r["content"]) == (user, content)), None)
        if not found:
            found = {"id": self.github.new_id(), "user": {"login": user}, "content": content}
            self.reactions.append(found)
        return found

    def reactions_of(self, user):
        return [r["content"] for r in self.reactions if r["user"]["login"] == user]

    def line_comment(self, user, text, path="app.py", line=1, reply_to=None):
        """A line comment. The comments of a published review are in `line_comments` too."""
        self.line_comments.append(self.github.new_comment(user, text) | {"path": path, "line": line}
                                  | ({"in_reply_to_id": reply_to} if reply_to else {}))
        return self.line_comments[-1]

    def reply(self, comment, user, text):
        return self.line_comment(user, text, comment["path"], comment["line"], comment["id"])

    def resolve(self, comment, user):
        """`user` resolves the discussion that starts with `comment`."""
        self.resolved[comment["id"]] = user

    def diff_lines(self, path):
        """The lines of the file on which GitHub accepts a comment: those that the diff shows."""
        diff = self.origin.git("diff", f"{self.base}...{self.head}", "--", path)
        return {n for start, count in re.findall(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", diff, re.M)
                for n in range(int(start), int(start) + int(count or 1))}

    def json(self, fields):
        counts = [row.split("\t")[:2] for row in
                  self.origin.git("diff", "--numstat", f"{self.base}...{self.head}").splitlines()]
        added, deleted = (sum(int(row[i]) for row in counts if row[i] != "-") for i in (0, 1))
        data = {"number": self.number, "title": self.title, "body": "", "state": self.state, "isDraft": self.draft,
                "author": {"login": self.author, "is_bot": self.is_bot}, "labels": [{"name": x} for x in self.labels],
                "baseRefName": self.base, "headRefName": self.branch, "headRefOid": self.head,
                "createdAt": self.created_at, "mergedAt": self.merged_at, "closedAt": self.closed_at,
                "url": f"https://github.com/{REPO}/pull/{self.number}", "changedFiles": len(counts),
                "additions": added if self.additions is None else self.additions,
                "deletions": deleted if self.deletions is None else self.deletions}
        return {field: data[field] for field in fields.split(",")}


class GitHub:
    """Answers the `gh` calls of the bot from memory and from the origin repository. An unknown call is an
    AssertionError, and the test fails at its end even when the bot caught the error."""

    API = [  # name of the call, method, path after repos/<REPO>/
        ("settings file", "GET", r"contents/(\.pr-review\.json)"), ("check-runs", "GET", r"commits/(\w+)/check-runs"),
        ("read status", "GET", r"commits/(\w+)/status"), ("set status", "POST", r"statuses/(\w+)"),
        ("reviews", "GET", r"pulls/(\d+)/reviews"), ("publish", "POST", r"pulls/(\d+)/reviews"),
        ("dismiss", "PUT", r"pulls/(\d+)/reviews/(\d+)/dismissals"), ("line comments", "GET", r"pulls/(\d+)/comments"),
        ("comments", "GET", r"issues/(\d+)/comments"), ("comment", "POST", r"issues/(\d+)/comments"),
        ("change comment", "PATCH", r"issues/comments/(\d+)"), ("delete comment", "DELETE", r"issues/comments/(\d+)"),
        ("reactions", "GET", r"issues/(\d+)/reactions"), ("reaction", "POST", r"issues/(\d+)/reactions"),
        ("delete reaction", "DELETE", r"issues/(\d+)/reactions/(\d+)"),
        ("add label", "POST", r"issues/(\d+)/labels"), ("remove label", "DELETE", r"issues/(\d+)/labels/(.+)")]
    WRITES = {"set status", "publish", "dismiss", "comment", "change comment", "delete comment", "reaction",
              "delete reaction", "add label", "remove label"}
    NAMES = {name for name, _, _ in API} | {"pr list", "pr view", "user", "repository", "threads"}

    def __init__(self, bot):
        self.bot, self.prs = bot, {}
        self.calls = []  # names of all calls, in order
        self.writes = []  # names of the calls that changed something, in order
        self.answers = {}  # the last answer to each call, by name
        self.statuses, self.checks, self.foreign = {}, {}, {}  # by sha
        self.failures, self.stops, self.last_id = {}, set(), 100
        self.dismissed = []  # ids of the dismissed reviews, in order

    def fail(self, name, text="gh: Bad gateway (HTTP 502)", times=None):
        """The calls with this name fail with `text`: the next `times` calls, or all of them."""
        assert name in self.NAMES, name
        self.failures[name] = [text, times]

    @property
    def login(self):
        """The login of the bot in its comments and reactions: that of an App has an ending."""
        return f"{ME}[bot]" if self.bot.app else ME

    def heal(self, name):
        self.failures.pop(name)

    def stop_after(self, name):
        """The bot's process ends (`Stopped`) right after GitHub accepted the next call with this name."""
        assert name in self.NAMES, name
        self.stops.add(name)

    def call(self, cmd, stdin):
        name, answer_it = self.route(cmd, stdin)
        self.calls.append(name)
        text, times = self.failures.get(name, (None, 0))
        if text:
            if times is not None:
                self.failures[name][1] -= 1
                if times <= 1:
                    self.heal(name)
            self.error(cmd, text)
        out = self.answers[name] = answer_it()
        if name in self.WRITES:
            self.writes.append(name)
        if name in self.stops:
            self.stops.remove(name)
            raise Stopped(name)
        return out if isinstance(out, str) else json.dumps(out)

    @staticmethod
    def error(cmd, text):
        raise RuntimeError(f"{' '.join(cmd[:4])}: {text} ")  # as `run` of prbot.py does

    def unknown(self, cmd):
        self.bot.problem(f"unknown call of gh: {' '.join(cmd)}")

    def route(self, cmd, stdin):
        """The name of a call and the function that answers it."""
        if cmd[1:3] in (("pr", "list"), ("pr", "view")):
            rest = list(cmd[3:] if cmd[2] == "list" else cmd[4:])
            options = dict(zip(rest[::2], rest[1::2]))
            if options.pop("-R", "") == REPO and "--json" in options:
                fields = options.pop("--json")
                if cmd[2] == "view" and not options:
                    return "pr view", lambda: self.view(cmd, fields)
                if cmd[2] == "list" and options in ({"--state": "open", "--limit": n} for n in ("100", "1000")):
                    return "pr list", lambda: [pr.json(fields) for _, pr in sorted(self.prs.items(), reverse=True)
                                               if pr.state == "OPEN"]
        if cmd[1] != "api":
            self.unknown(cmd)
        method, path, fields, headers, jq, rest = None, "", {}, [], None, iter(cmd[2:])
        all_pages = "--paginate" in cmd
        for word in rest:
            if word == "-X":
                method = next(rest)
            elif word in ("-f", "-F"):  # `-F` sends a number as a number, `-f` sends each value as text
                key, value = next(rest).split("=", 1)
                fields[key] = int(value) if word == "-F" and value.isdigit() else value
            elif word == "-H":
                headers.append(next(rest))
            elif word == "--jq":
                jq = next(rest)
            elif word == "--input" and next(rest) == "-":
                fields = json.loads(stdin)
            elif not path and not word.startswith("-"):
                path = word
            elif word != "--paginate":
                self.unknown(cmd)
        method = method or ("POST" if fields else "GET")
        path, _, query = path.partition("?")
        query = {k: v[0] for k, v in parse_qs(query).items()} | {"all_pages": all_pages}
        if (path, method, jq) == ("user", "GET", ".login"):
            return "user", lambda: ME + "\n"
        if (path, method, jq) == (f"repos/{REPO}", "GET", ".default_branch"):
            return "repository", lambda: "main\n"
        if path == "graphql" and "reviewThreads" in fields.get("query", ""):
            if f"{fields.get('o')}/{fields.get('n')}" == REPO and isinstance(fields.get("p"), int):
                return "threads", lambda: self.graphql(cmd, fields["query"], self.threads(self.prs[fields["p"]]))
        for name, kind, pattern in self.API:
            if kind == method and not jq and (m := re.fullmatch(f"repos/{REPO}/{pattern}", path)):
                if name == "settings file" and headers != ["Accept: application/vnd.github.raw"]:
                    break
                return name, lambda: self.answer(name, cmd, m.groups(), fields, query)
        self.unknown(cmd)

    def view(self, cmd, fields):
        if int(cmd[3]) not in self.prs:
            self.error(cmd, f"GraphQL: Could not resolve to a PullRequest with the number of {cmd[3]}. "
                            "(repository.pullRequest)")
        return self.prs[int(cmd[3])].json(fields)

    def answer(self, name, cmd, args, fields, query):
        if name == "settings file":  # the default branch, unless the call names another one
            try:
                return self.bot.origin.git("show", f"{query.get('ref', 'main')}:{args[0]}")
            except RuntimeError:
                self.error(cmd, "gh: Not Found (HTTP 404)")
        if name == "check-runs":
            return {"check_runs": [{"name": check, "status": "completed" if result else "in_progress",
                                    "conclusion": result} for check, result in self.checks.get(args[0], {}).items()]}
        if name == "read status":  # GitHub gives the last status of each context
            last = {s.context: s for s in self.foreign.get(args[0], []) + self.statuses.get(args[0], [])}
            return {"statuses": [{"context": s.context, "state": s.state} for s in last.values()]}
        if name == "set status":
            self.statuses.setdefault(args[0], []).append(
                Status(fields["context"], fields["state"], fields["description"], fields.get("target_url", "")))
            return {}
        if name in ("change comment", "delete comment"):
            return self.change_comment(cmd, int(args[0]), fields.get("body"))
        pr = self.prs[int(args[0])]
        if name in ("comments", "reactions"):  # without `--paginate` GitHub gives only the first page
            found = pr.comments if name == "comments" else pr.reactions
            return found if query["all_pages"] else found[:int(query.get("per_page", 30))]
        if name == "comment":
            return pr.comment(self.login, fields["body"])
        if name == "reaction":
            return pr.react(self.login, fields["content"])
        if name == "delete reaction":
            found = next((r for r in pr.reactions if r["id"] == int(args[1])), None)
            if not found:
                self.error(cmd, "gh: Not Found (HTTP 404)")
            pr.reactions.remove(found)
            return ""
        if name == "reviews":
            return pr.reviews
        if name == "publish":
            return self.publish(pr, fields, cmd)
        if name == "dismiss":
            next(r for r in pr.reviews if r["id"] == int(args[1]))["state"] = "DISMISSED"
            self.dismissed.append(int(args[1]))
        elif name == "line comments":
            return pr.line_comments[::-1]
        elif name == "add label":
            pr.labels.append(fields["labels[]"])
        elif name == "remove label":
            if args[1] not in pr.labels:
                self.error(cmd, "gh: Label does not exist (HTTP 404)")
            pr.labels.remove(args[1])
        return {}

    def change_comment(self, cmd, number, text):
        """Changes the general comment with this id, or deletes it when `text` is None."""
        for pr in self.prs.values():
            for comment in pr.comments:
                if comment["id"] == number:
                    if text is None:
                        pr.comments.remove(comment)
                        return ""
                    comment["body"] = text
                    return comment
        self.error(cmd, "gh: Not Found (HTTP 404)")

    def publish(self, pr, data, cmd):
        if data["event"] == "APPROVE" and pr.author == ME:
            self.error(cmd, "gh: Can not approve your own pull request (HTTP 422)")
        if any(c[key] not in pr.diff_lines(c["path"]) for c in data["comments"] for key in ("start_line", "line")
               if key in c):
            self.error(cmd, "gh: Line could not be resolved (HTTP 422)")
        number = self.new_id()
        review = {"id": number, "user": {"login": ME}, "commit_id": data["commit_id"], "body": data["body"],
                  "state": {"APPROVE": "APPROVED", "COMMENT": "COMMENTED"}[data["event"]], "comments": data["comments"],
                  "html_url": f"https://github.com/{REPO}/pull/{pr.number}#pullrequestreview-{number}",
                  "submitted_at": self.bot.clock.iso()}
        pr.reviews.append(review)
        for c in data["comments"]:
            pr.line_comment(ME, c["body"], c["path"], c["line"])
        return review

    @staticmethod
    def threads(pr):
        nodes = [{"isResolved": c["id"] in pr.resolved, "comments": {"nodes": [{"databaseId": c["id"]}]},
                  "resolvedBy": {"login": pr.resolved[c["id"]]} if c["id"] in pr.resolved else None}
                 for c in pr.line_comments if "in_reply_to_id" not in c]
        return {"repository": {"pullRequest": {"reviewThreads": {"nodes": nodes}}}}

    def graphql(self, cmd, query, data):
        """The part of `data` that the query names, as GitHub gives it. The arguments in the query are not checked."""
        def select(data, fields):
            if isinstance(data, list):
                return [select(item, fields) for item in data]
            if data is not None and isinstance(data, dict) != bool(fields):
                raise KeyError("an object needs a list of fields, and only an object has one")
            return {name: select(data[name], sub) for name, sub in fields.items()} if data and fields else data

        tree, name = {}, None  # {field: {its fields}}
        path = [tree]
        try:
            for word in re.findall(r"\w+|[{}]", re.sub(r"\(.*?\)", "", query)):
                if word == "{":
                    path.append(path[-1][name])
                elif word == "}":
                    path.pop()
                else:
                    name = word
                    path[-1][name] = {}
            if path == [tree]:
                return {"data": select({"query": data}, tree)["query"]}
        except (KeyError, IndexError):
            pass
        self.unknown(cmd)

    def new_id(self):
        self.last_id += 1
        return self.last_id

    def new_comment(self, user, text):
        return {"id": self.new_id(), "user": {"login": user}, "body": text, "created_at": self.bot.clock.iso()}


class App:
    """Answers the calls that the bot makes as the GitHub App (`app_api`). Each sign-in gives a new token."""

    def __init__(self, repos=(REPO,)):
        self.repos, self.tokens, self.error = list(repos), [], None

    def api(self, path, token, method="GET"):
        if self.error:
            raise OSError(self.error)
        if path == "/app/installations?per_page=100":
            return [{"id": 1, "suspended_at": None}]
        if path == "/app/installations/1/access_tokens" and method == "POST":
            self.tokens.append(f"app-token-{len(self.tokens) + 1}")
            return {"token": self.tokens[-1]}
        if path == "/installation/repositories?per_page=100&page=1":
            return {"repositories": [{"full_name": name, "archived": False} for name in self.repos]}
        if path in [f"/repos/{name}/installation" for name in self.repos]:
            return {"id": 1, "app_slug": ME}
        raise AssertionError(f"unknown call of the App: {method} {path}")


class Reviewer:
    """Stands in for `claude`: gives `answer`, or fails with the text `error`."""

    def __init__(self, bot):
        self.bot, self.answer, self.error, self.calls = bot, answer(), None, []
        self.output = None  # the result of `claude` when it fails, for example `refusal()`
        self.limits = self.usage = None  # what `rate_limits` and `model_usage` give; None: the model does not report it
        self.reply = "OK"  # the answer to a question without a schema

    def run(self, cmd, input, cwd, **_):
        files = {f.name: f.read_text() for f in sorted(Path(cwd).iterdir()) if f.is_file()}
        self.calls.append(ReviewerCall(input, list(cmd), files, copy.deepcopy(self.bot.github.statuses)))
        if cmd[cmd.index("--output-format") + 1] != "stream-json" or "--verbose" not in cmd:
            self.bot.problem(f"claude is not asked for a stream: {cmd}")
        if self.error:
            return subprocess.CompletedProcess(cmd, 1, stream(None, self.limits), self.error)
        given = {"structured_output": self.answer} if "--json-schema" in cmd else {"result": self.reply}
        usage = {"modelUsage": self.usage} if self.usage is not None else {}
        return subprocess.CompletedProcess(cmd, 1 if self.output else 0, stream((self.output or given) | usage, self.limits), "")


def stop_server(server, thread):
    """Closes the listening socket `server` after the end of `thread`, which accepts its connections. `close` alone does
    not wake the thread: it goes on waiting on the number of the socket. The next test gets the same number for its own
    server, and the old thread can take a connection of it and answer from a folder that is gone."""
    server.shutdown(socket.SHUT_RDWR)  # `accept` fails now
    thread.join(30)
    assert not thread.is_alive(), "the thread of the server has not ended"
    server.close()


class Bot:
    """The bot in the folder `home`, with its GitHub, reviewer and clock."""

    def __init__(self, folder):
        self.home, self.problems = folder / "auto-review", []
        self.home.mkdir()
        for file in [SOURCE / "config.json", *SOURCE.glob("*.md")]:
            shutil.copy(file, self.home)
        shutil.copy(SOURCE / "bridge.py", self.home)
        shutil.copy(os.environ.get("PRBOT_UNDER_TEST") or SOURCE / "prbot.py", self.home / "prbot.py")
        tree = ast.parse((self.home / "prbot.py").read_text())
        self.main = ast.Module([tree.body.pop()], [])  # `if __name__ == "__main__":`
        self.code = compile(tree, self.home / "prbot.py", "exec")
        self.data = self.home / "data" / REPO.replace("/", "__")
        self.data.mkdir(parents=True)
        (self.data / "log.txt").touch()  # the timer's `tick` creates it before `work` runs
        self.clock = Clock()
        self.origin = Origin(folder / "github" / f"{REPO}.git", self.clock)
        self.github, self.reviewer = GitHub(self), Reviewer(self)
        self.app = None  # `use_app` sets it
        self.workers = 0  # how many background workers `tick` started
        self.output = ""  # what the last command printed
        self.configure(server={"claude_config_dir": str(folder / "claude"), "repos": {REPO: {}}})

    def problem(self, text):
        self.problems.append(text)
        raise AssertionError(text)

    def configure(self, common={}, server={}, repo={}, dashboard={}, team={}, since=None):
        """Adds settings: `common` to config.json, `server` to config.local.json, `repo` to its part for this
        repository, `dashboard` to the common values of the team leads and `team` to their values for this repository.
        `since`: when the bot found the repository ("2026-01-10T12:00:00Z")."""
        local = self.home / "config.local.json"
        for path, changes in ((self.home / "config.json", common), (local, server)):
            path.write_text(json.dumps((json.loads(path.read_text()) if path.exists() else {}) | changes))
        if repo:
            found = json.loads(local.read_text())
            found["repos"][REPO] |= repo
            local.write_text(json.dumps(found))
        if since:
            (self.home / "data" / "repos.json").write_text(json.dumps({REPO: {"since": since}}))
        if dashboard or team:
            file = self.home / "data" / "team-settings.json"
            found = json.loads(file.read_text()) if file.exists() else {"common": {}, "repository": {}}
            file.write_text(json.dumps({"common": found["common"] | dashboard, "repository": found["repository"] | team}))
            os.environ["PRBOT_TEAM_SETTINGS"] = str(file)  # `BotCase` restores the environment
        self.load()

    def use_app(self, *repos):
        """The bot works as a GitHub App that is installed on `repos` (or on the repository under review)."""
        self.app = App(repos or (REPO,))
        self.configure(server={"github_app": {"app_id": 7, "key": "/none/app.pem"}})

    def load(self):
        """A new process of the bot: `prbot` is a fresh module that reads the files of the temporary folder."""
        self.prbot = prbot = types.ModuleType("prbot")
        prbot.__file__ = str(self.home / "prbot.py")
        exec(self.code, prbot.__dict__)
        real_run = prbot.run

        def run(*cmd, stdin=None):
            return self.github.call(cmd, stdin) if cmd[0] == "gh" else real_run(*cmd, stdin=stdin)

        prbot.run = run
        if self.app:
            prbot.app_api, prbot.app_jwt = self.app.api, lambda: "jwt"
        prbot.time = self.clock
        prbot.subprocess = types.SimpleNamespace(run=self.run_program, Popen=self.start_worker, PIPE=subprocess.PIPE,
                                                 DEVNULL=subprocess.DEVNULL,
                                                 TimeoutExpired=subprocess.TimeoutExpired)
        return prbot

    def run_program(self, cmd, **options):
        if cmd[0] == "claude":
            return self.reviewer.run(cmd, **options)
        if cmd[0] != "git":
            self.problem(f"unknown program: {cmd}")
        return subprocess.run(cmd, **options)

    def start_worker(self, cmd, **_):
        if cmd[1:] != [str(self.home / "prbot.py"), "work"]:
            self.problem(f"unknown background program: {cmd}")
        self.workers += 1

    def command(self, *args):
        """Runs `prbot.py <args>` for the repository, as a new process, and returns its exit code:
        "tick" looks for work, "work" reviews all that waits, "review", 1 is a person's request."""
        prbot, out = self.load(), io.StringIO()
        prbot.__name__ = "__main__"
        try:
            with mock.patch("sys.argv", ["prbot.py", *map(str, args)]), contextlib.redirect_stdout(out):
                exec(compile(self.main, prbot.__file__, "exec"), prbot.__dict__)
        except SystemExit as e:
            return e.code or 0
        finally:
            self.output = out.getvalue()
        return 0

    def bridge(self, *args, publish="go"):
        """Runs `bridge.py <args>`, as a new process, and returns its messages; the exit code is in `exit_code`.
        `publish`: the answer of the server to the question whether to publish."""
        prbot, out = self.load(), io.StringIO()
        bridge = types.ModuleType("bridge")
        exec(compile((self.home / "bridge.py").read_text(), self.home / "bridge.py", "exec"), bridge.__dict__)

        def answer_server():
            self.asked_at = list(self.github.writes)  # what the bot had written to GitHub when it asked
            return publish

        with mock.patch.dict(sys.modules, prbot=prbot), contextlib.redirect_stdout(out):
            self.exit_code = bridge.main([str(arg) for arg in args], answer_server)
        return [json.loads(line) for line in out.getvalue().splitlines()]

    def settings(self):
        """The settings a new process works with, after it read the repository's file (at most every 15 minutes)."""
        self.command("status")
        return dict(self.prbot.CFG)

    def waiting(self):
        """What a new process selects: (numbers of the pull requests in order, seconds until a quiet time ends or 0).
        Only `command("tick")` saves when a commit was first seen, so run it after each push whose age counts."""
        prbot = self.load()
        prbot.refresh_repo_settings()
        todo, _, soon = prbot.waiting()
        return todo, soon

    @property
    def log(self):
        return (self.data / "log.txt").read_text()

    def open_pr(self, number=None, files=None, title="Add a greeting", base="main", branch=None, author="dev",
                is_bot=False, labels=(), draft=False, created_at=None, additions=None, deletions=None):
        """Opens a pull request with one commit. `files`: {path: text}; the default adds `app.py` with one line."""
        number = number or max(self.github.prs, default=0) + 1
        pr = PullRequest(self, number, files or {"app.py": "print('hello')\n"}, title, base, branch, author, is_bot,
                         labels, draft, created_at, additions, deletions)
        self.github.prs[number] = pr
        return pr

    def commit(self, files, branch="main"):
        """A commit on a branch of the repository itself, e.g. `.pr-review.json` on `main`."""
        return self.origin.commit(files, branch)

    def write_repo_file(self, settings):
        """Puts `.pr-review.json` on the default branch: an object or list as JSON, a string as it is.
        None deletes the file."""
        text = settings if settings is None or isinstance(settings, str) else json.dumps(settings)
        return self.commit({".pr-review.json": text})


class BotCase(unittest.TestCase):
    """A test with its own bot in `self.bot`. Nothing outside its temporary folder is read or written, except the
    source files that are copied."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="prbot-test-")
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        config = self.folder / "gitconfig"
        config.write_text(f'[user]\nname = Dev\nemail = dev@example.com\n[url "{self.folder}/github/"]\n'
                          "insteadOf = https://github.com/\n[gc]\nauto = 0\n[maintenance]\nauto = false\n")
        env = {"PATH": os.environ["PATH"], "HOME": str(self.folder), "TMPDIR": str(self.folder), "LANG": "C.UTF-8",
               "PRBOT_REPO": REPO, "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_ALLOW_PROTOCOL": "file"}
        if os.environ.get("PRBOT_UNDER_TEST"):
            env["PRBOT_UNDER_TEST"] = str(Path(os.environ["PRBOT_UNDER_TEST"]).resolve())
        patch = mock.patch.dict(os.environ, env, clear=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.bot = Bot(self.folder)
        self.addCleanup(lambda: self.assertEqual(self.bot.problems, [], "the bot did something the stubs do not know"))
