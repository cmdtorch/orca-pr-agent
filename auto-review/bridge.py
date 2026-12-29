#!/usr/bin/python3
"""The connection between the server and the reviewer (`prbot.py`). The server starts it as a process for each command.

COMMANDS
    bridge.py repos
    bridge.py select [<number>]
    bridge.py run <number> --attempt <n> [--asked]
    bridge.py recover <number>
    bridge.py status <number> error|pending <text> [--head <sha>] [--always]
    bridge.py signals <number> [--reaction eyes|rocket] [--comment <text>]
    bridge.py settings
    bridge.py limits

ENVIRONMENT
    PRBOT_REPO           "owner/name". Every command needs it, except `repos`, `limits`, and `settings` without a
                         repository.
    PRBOT_TEAM_SETTINGS  path of a JSON file (optional). Every key is optional:
                         {"common": {setting: value},      values of the team leads for all repositories
                          "repository": {setting: value},  values of the team leads for PRBOT_REPO
                          "since": "2026-01-10T12:00:00Z"} when the server found PRBOT_REPO, in UTC and in this form:
                                                           a never reviewed pull request opened before it is skipped
                         Without `since` the time counts at which `repos` saw the repository first. A file that is
                         named but cannot be read is an error. Unknown settings and wrong types are ignored.
    GITHUB_APP_ID, GITHUB_APP_KEY_FILE   the App, when config.local.json has no `github_app`
    CLAUDE_CODE_OAUTH_TOKEN, PATH, HOME  for `claude`, `gh` and `git`. PATH is used as it is.

OUTPUT: one JSON object on each line of stdout. `event` names the kind. Each secret that this process knows (every token
of GitHub that it got, the token of the model) is `***` in all texts. stderr is empty, except for wrong arguments and a
crash of Python. First come any number of messages of progress, then exactly one final message.

Progress:
    {"event": "log", "text": str, "problem": bool}      a line for the log; `problem`: an operation failed
    {"event": "status", "state": "pending" | "success" | "failure" | "error", "head": sha}
                                                        GitHub has just taken this commit status of the bot
and only from `run`:
    {"event": "pull_request", "pull_request": PULL}     the pull request at the start
    {"event": "step", "name": "code ready" | "reviewer asked" | "reviewer answered" | "published"}
    {"event": "limits", "five_hour": WINDOW | null, "week": WINDOW | null}
                                                        the limits of the subscription, at the end of the model's work;
                                                        at least one is known. No message: the model did not report them
    {"event": "tokens", "tokens": int}                  all tokens of this attempt: read and written, by all models, the
                                                        cache included. No message: unknown, which is not 0
    {"event": "publishing"}                             the question whether to publish: see STDIN
`limits` and `tokens` come at most once each, before `reviewer answered`, and also when the attempt fails after that.
Progress messages have no time: the server takes the time at which it reads them.

WINDOW: {"used_percent": int, "resets_at": time | null}
    `used_percent` is from 0 to 100 and rounded down: 100 means that the limit is used up.

Final, with the exit code of the process:
    0  {"event": "result", ...}                         see RESULTS
    1  {"event": "error", "code": CODE, "text": str}    `run` adds "head": sha | null, the commit of the attempt.
                                                        The code "limit" adds "limit" and "resets_at"
    3  {"event": "stopped"}                             only `run`: it was told to stop, and published nothing after that
    2  wrong arguments: no message, a text on stderr
A process that ends with no final message was killed or crashed.

CODE: "model_sign_in"       the model refused the sign-in; `text` says so
      "limit"               only `run`: the model gave no answer, because a limit of the subscription is used up.
                            "limit": "five_hour" | "week" | null (another limit, or its name is not known).
                            "resets_at": time | null (not known). The message `limits` of the same attempt can say less
                            than 100 for this limit: the refusal counts
      "not_found"           the number is not a pull request of the repository (GitHub gives one answer for an issue and
                            for a number that does not exist)
      "unknown_repository"  the reviewer does not know since when it knows the repository: run `repos` first or give
                            `since`. Otherwise all old pull requests would be selected.
      "busy"                another process works on the repository, also after 30 seconds
      "failed"              anything else, for example GitHub did not answer

PULL: {"number": int, "title": str, "author": login, "head": sha, "draft": bool, "state": "OPEN" | "CLOSED" | "MERGED",
       "url": str, "created_at": time, "merged_at": time | null, "closed_at": time | null,
       "reviewed": sha of the last reviewed commit | null, "skipped": bool, "selected": bool}
    Times are texts like "2026-01-10T12:00:00Z". `skipped`: a skip rule covers it, or it is older than the repository.
    `selected`: it is open, not skipped, and its last commit is not reviewed. The server adds what only it knows: a
    cancelled commit, the attempts, whether the repository is on, and the quiet time, which counts when `reviewed` is
    not null.

RESULTS
repos     {"repositories": [{"name": "owner/name", "skipped": bool, "since": time | null}]}
          `skipped`: `skip_repos` of the server file covers it. GitHub did not answer: an error, never a short list.
select    {"quiet_minutes": int, "pull_requests": [PULL]}
          Without a number: the open ones by number, at most 1000. With a number: this one, in any state.
run       {"outcome": ..., "head": sha of the commit, ...}; it can be newer than the commit at the start
          "published"  the review is on GitHub. Also "url", "published_at", "approved": bool, "model", "verdict":
                       "ready" | "not ready", "risk": "low" | "medium" | "high", "summary", "findings": [{"severity",
                       "category", "confidence": int, "confirmed": bool, "title", "text", "file", "line": int}]
          "unchanged"  only the base branch was merged in since the last review. Also "note", and "url" of that review.
          "skipped"    not asked for, and a skip rule covers the pull request now. The reviewer was not asked.
          "closed"     the pull request is not open. The reviewer was not asked.
          "dry_run"    `dry_run` is on: nothing was sent. `reviewed` does not change, so `select` selects it again.
recover   {"outcome": "published", ... as above} when an earlier attempt of the last review published it: the state is
          completed and the commit gets its final status. {"outcome": "none", "head": sha | null} otherwise.
status    {"head": sha | null, "before": "pending" | "success" | "failure" | "error" | null, "set": bool}
          `before`: the status that the commit had from the bot.
signals   {"reaction": "eyes" | "rocket" | null, "comment": {"id": int, "text": str} | null,
           "refused": {"reaction": str, "comment": str}, "off": ["reaction", "comment"]}
          What the pull request has now from the bot, also when nothing had to change. See SIGNALS.
settings  {"settings": {name: {"value": ..., "source": PLACE}}}
          PLACE, the weakest first: "config" (config.json), "server" (config.local.json), "team_common",
          "repository_file" (.pr-review.json), "team_repository", "server_repository" (`repos` in config.local.json).
          Without PRBOT_REPO only the first three. It gives a fixed list (SHOWN): what a team lead can set, the approval
          settings and `skip_repos`. The App, the paths and all other settings are never in it.
limits    {"answered": bool, "five_hour": WINDOW | null, "week": WINDOW | null, "limit": ..., "resets_at": ...}
          It asks the model of the common settings one short question, without tools and without GitHub, and gives no
          messages of progress. `answered`: the model works. The windows are null when the model did not report them.
          `limit` and `resets_at` are those of the code "limit" when a used-up limit refused the question, else null.
          The model did not answer for another reason: an error, "model_sign_in" or "failed". It ends within 2 minutes.

RUN
    --attempt  the number of this attempt, from 1. The server counts. A failed attempt with n >= 3 sets the commit status
               "error" with the text "The review failed"; an earlier one leaves the status as it is, and so do
               the codes "limit", "busy", "not_found" and "unknown_repository". 1 begins a new review: what was
               published before does not count as its result.
    --asked    a team lead asked: skip rules do not count, and an unchanged pull request gets a new review too.
    When an earlier attempt of the same review was interrupted after its publishing, the next attempt finds that review:
    `published` comes with no steps `reviewer asked` and `published`, no question, and nothing new on GitHub.
    After `go` an attempt can fail although GitHub took the review (the answer was lost). So call `recover` before a last
    attempt that got `go`, or was interrupted, counts as failed.

STDIN of `run`: a pipe that stays open. After `publishing` the server writes `go` or `stop` and a newline. Until then
nothing of the review is on GitHub, except the status `pending`. `stop`, any other text and the end of stdin end the run,
also at an earlier time: so the reviewer ends when the server dies. After `go` stdin is not read.

STOP: start `run` in its own session (`start_new_session=True`) and send TERM to its process group. The reviewer and its
`claude` end at once, the message is `stopped`, and the status stays: call `status`. After 5 seconds use KILL.

STATUS: `error` is set only when the present status of the bot is `pending`; with --always any status is replaced.
`pending` is for a review that waits for a limit. It replaces any status, with and without --always, so do not send it
for a commit whose review runs or has ended. A text is cut after 140 characters.
Without --head it is the commit of the last attempt. `dry_run` or an empty `status_check`: nothing is read or set.
GitHub refused the status: an error, "failed".

SIGNALS: the options are the whole wanted state. Without --reaction the bot has no reaction after the call, and without
--comment (or with an empty text) no comment about a delay. A second equal call changes nothing. Only 👀 and 🚀 of the
bot and its comments with a hidden mark are changed or deleted, so a comment is found without its number. A thing that
is gone already counts as deleted. The command can run during a `run`, but not twice at one time for a pull request.
    refused  {} when all is well. Each part that GitHub refused is a key, with the text of the problem. The other part is
             done all the same, the final message is a `result` and the exit code is 0. Nothing is written to the log:
             no message `log` comes. `reaction` or `comment` says what is there as far as the bot knows, for example the
             old comment when its deletion was refused. The key `reaction` or `comment` is missing when GitHub refused
             the reading: what is there is not known. Call again until the part is not refused, also when the wanted
             state changes to the one that is there: GitHub can have done a thing whose answer was lost.
    off      the parts that the settings switch off, whatever was asked for. `dry_run`: both; nothing is read or sent,
             and both values are null. An empty `reaction`: "reaction"; a reaction that the bot has is deleted.
    An error ("failed") comes when nothing was tried, for example because the sign-in at GitHub failed.
"""
import argparse
import contextlib
import fcntl
import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time

BUSY = 30  # seconds to wait for another process on the same repository: an interrupted one ends in this time
FIELDS = ("number,title,author,labels,isDraft,headRefOid,baseRefName,headRefName,state,url,createdAt,mergedAt,"
          "closedAt")
REACTIONS = ["eyes", "rocket"]  # the review waits, the review runs
LATE = "<!-- pr-review: late -->"  # marks a comment about a delay; people do not see it
APPROVAL = ["approve_others", "approve_max_changed_lines", "approve_needs_ci", "approve_block_sensitive"]


class Stop(BaseException):
    """The run ends here. Not an Exception: the reviewer must not take it for a failed attempt."""


class Problem(Exception):
    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


class Messages:
    """Writes the messages, and hides in them each secret that the process got so far."""

    def __init__(self, out):
        self.out, self.secrets = out, set()

    def __call__(self, event, **data):
        self.secrets |= {os.environ.get(name) for name in ("GH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY")}
        self.out.write(json.dumps({"event": event, **self.hide(data)}, ensure_ascii=False) + "\n")
        self.out.flush()

    def hide(self, value):
        if isinstance(value, dict):
            return {key: self.hide(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self.hide(item) for item in value]
        if isinstance(value, str):
            for secret in sorted(filter(None, self.secrets), key=len, reverse=True):
                value = value.replace(secret, "***")
        return value


def server_answers():
    """Reads stdin in a thread. Returns the function that waits for `go`. Any other end of the waiting is a TERM to this
    process and to its `claude`; TERM raises `Stop`."""
    answers = queue.SimpleQueue()

    def stop(*_):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)  # the cleaning up must not be stopped
        raise Stop

    def listen():
        text = b""
        while b"\n" not in text and (part := os.read(0, 100)):  # not sys.stdin: its lock can block the end of Python
            text += part
        if text.strip() == b"go":
            answers.put("go")
        elif os.getpgrp() == os.getpid():
            os.killpg(0, signal.SIGTERM)
        else:
            os.kill(os.getpid(), signal.SIGTERM)

    signal.signal(signal.SIGTERM, stop)
    threading.Thread(target=listen, daemon=True).start()
    return answers.get


@contextlib.contextmanager
def alone(prbot):
    """One process at a time works on the clone and the state of a repository."""
    with (prbot.DATA / "lock").open("w") as lock:
        until = time.monotonic() + BUSY
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > until:
                    raise Problem("busy", "Another process works on this repository") from None
                time.sleep(0.2)
        yield


def sign_in(prbot):
    prbot.DATA.mkdir(parents=True, exist_ok=True)
    if prbot.APP:
        prbot.app_login()
    prbot.refresh_repo_settings()


def check_known(prbot):
    if prbot.APP and prbot.ALL.get("discover", True) and not prbot.SINCE:
        raise Problem("unknown_repository", f"It is not known since when the bot knows {prbot.REPO}: run `repos` first")


def pull(prbot, pr, state):
    skipped, head = prbot.left_alone(pr, state), pr["headRefOid"]
    return {"number": pr["number"], "title": pr["title"], "author": pr["author"].get("login"), "head": head,
            "draft": pr["isDraft"], "state": pr["state"], "url": pr["url"], "created_at": pr["createdAt"],
            "merged_at": pr["mergedAt"], "closed_at": pr["closedAt"], "reviewed": state.get("reviewed"),
            "skipped": skipped,
            "selected": pr["state"] == "OPEN" and not skipped and state.get("reviewed") != head}


def view(prbot, number):
    try:
        pr = json.loads(prbot.run("gh", "pr", "view", str(number), "-R", prbot.REPO, "--json", FIELDS))
    except RuntimeError as e:
        if "Could not resolve to a PullRequest" in str(e):
            raise Problem("not_found", f"{number} is not a pull request of {prbot.REPO}") from None
        raise
    return pull(prbot, pr, prbot.load().get(str(number), {}))


def repos(prbot, args, tell):
    prbot.ROOT.mkdir(exist_ok=True)
    with (prbot.ROOT / "repos.lock").open("w") as lock:  # two processes must not write the list at one time
        fcntl.flock(lock, fcntl.LOCK_EX)
        names, known = prbot.find_repos(), prbot.read(prbot.KNOWN, {})
    skip = prbot.ALL.get("skip_repos", [])
    return {"repositories": [{"name": name, "skipped": prbot.matches(name, skip),
                              "since": (known.get(name) or {}).get("since")} for name in names]}


def select(prbot, args, tell):
    check_known(prbot)
    sign_in(prbot)
    if args.number is not None:
        found = [view(prbot, args.number)]
    else:
        state = prbot.load()
        prs = json.loads(prbot.run("gh", "pr", "list", "-R", prbot.REPO, "--state", "open", "--limit", "1000", "--json",
                                   FIELDS))
        found = [pull(prbot, pr, state.get(str(pr["number"]), {})) for pr in sorted(prs, key=lambda p: p["number"])]
    return {"quiet_minutes": prbot.CFG["quiet_minutes"], "pull_requests": found}


def published(state):
    """The result of a review that is on GitHub, from the state that `finish` of prbot.py wrote."""
    review, limit = state["review"], state.get("min_confidence", 0)
    return {"outcome": "published", "head": state["reviewed"], "url": state["url"],
            "published_at": state.get("published_at"), "approved": bool(state.get("approval")),
            "model": state.get("model"), "verdict": "ready" if review["ready"] else "not ready", "risk": review["risk"],
            "summary": review["summary"], "findings": [
                {"severity": c["severity"], "category": c["category"], "confidence": c.get("confidence"),
                 "confirmed": c.get("confidence", 10) >= limit, "title": c["title"], "text": c["body"], "file": c["path"],
                 "line": c["line"]} for c in review["comments"]]}


def earlier_attempt(prbot, number, head):
    """The result of an earlier attempt of the same review on the commit `head`, or None. It also does what that attempt
    did not come to: the state and the final status."""
    state = prbot.load().get(str(number), {})
    if head and state.get("posting") == state.get("head") == head and (old := prbot.posted(number, head)):
        prbot.update(number, published_at=old.get("submitted_at"),
                     **{"approval": old["id"]} if old["state"] == "APPROVED" else {})
        prbot.finish(number, old["html_url"])
    elif head and state.get("reviewed") == state.get("head") == head and state.get("url") != state.get("url_before"):
        prbot.finish(number, state["url"])  # once more: the attempt can have ended before the status was set
    else:
        return None
    return published(prbot.load()[str(number)])


def begun(prbot, number):
    """The file that says: a new review began, and `url_before` does not yet hold what was published before it. The first
    attempt makes it before anything can fail, also without the lock, under which alone the state may be written."""
    return prbot.DATA / f"begun-{number}"


def note_before(prbot, number):
    """Under the lock: writes `url_before` for a review that began, also when its first attempt did not come to it."""
    if begun(prbot, number).exists():
        if state := prbot.load().get(str(number)):
            prbot.update(number, url_before=state.get("url"))
        begun(prbot, number).unlink()


def run(prbot, args, tell):
    prbot.DATA.mkdir(parents=True, exist_ok=True)
    if args.attempt == 1:
        begun(prbot, args.number).touch()
    check_known(prbot)
    number, seen = args.number, {"head": None, "at_start": None}
    with alone(prbot):
        try:
            return review(prbot, args, tell, seen)
        except Exception as e:
            state = prbot.load().get(str(number), {})
            e.head = seen["head"] or (None if isinstance(e, Problem) else state.get("try_head"))
            # The reviewer itself sets this status, but not when it failed before it counted the attempt. A commit that
            # came after the start is on its first attempt.
            not_counted = not seen["at_start"] or (state.get("try_head") == seen["at_start"]
                                                   and state.get("attempts", 0) < args.attempt)
            if args.attempt >= prbot.MAX_ATTEMPTS and e.head and not_counted:
                prbot.set_status(number, "error", "The review failed", head=e.head)
            raise
        finally:
            if prbot.LOG.exists():
                prbot.tidy()


def review(prbot, args, tell, seen):
    number = args.number
    note_before(prbot, number)
    sign_in(prbot)
    pr = view(prbot, number)
    head = seen["head"] = seen["at_start"] = pr["head"]
    tell("pull_request", pull_request=pr)
    if args.attempt > 1 and (result := earlier_attempt(prbot, number, head)):
        return result
    if pr["state"] != "OPEN":
        return {"outcome": "closed", "head": head}
    if pr["skipped"] and not args.asked:
        return {"outcome": "skipped", "head": head}
    prbot.update(number, try_head=head, attempts=args.attempt - 1, head=None)  # the reviewer adds this attempt
    happened = {}

    def listen(event, **data):
        happened[event] = data
        if event not in ("failed", "unchanged"):
            tell(event, **data)
        if event == "publishing" and args.answer() != "go":
            raise Stop

    prbot.tell = listen
    prbot.review(number, asked=args.asked, react=False)  # the command `signals` does it
    state = prbot.load()[str(number)]
    seen["head"] = head = state.get("head") or state["try_head"]  # a commit can have come since `view`
    if "failed" in happened:
        raise happened["failed"]["error"]
    if "unchanged" in happened:
        return {"outcome": "unchanged", "head": head, "url": state["url"], "note": "Only the base branch was merged in"}
    if state["status"] == "dry-run":
        return {"outcome": "dry_run", "head": head}
    return published(state)


def recover(prbot, args, tell):
    sign_in(prbot)
    with alone(prbot):
        note_before(prbot, args.number)
        state = prbot.load().get(str(args.number), {})
        head = state.get("head") or state.get("try_head")
        return earlier_attempt(prbot, args.number, head) or {"outcome": "none", "head": head}


def status(prbot, args, tell):
    sign_in(prbot)
    state = prbot.load().get(str(args.number), {})
    head, context = args.head or state.get("head") or state.get("try_head"), prbot.CFG.get("status_check")
    if not head or not context or prbot.CFG["dry_run"]:
        return {"head": head, "before": None, "set": False}
    found = json.loads(prbot.run("gh", "api", f"repos/{prbot.REPO}/commits/{head}/status?per_page=100"))["statuses"]
    before = next((s["state"] for s in found if s["context"] == context), None)
    if args.state == "error" and not args.always and before != "pending":
        return {"head": head, "before": before, "set": False}
    problems = []

    def listen(event, **data):
        problems.extend([data["text"]] if data.get("problem") else [])
        tell(event, **data)

    prbot.tell = listen
    if not prbot.set_status(args.number, args.state, args.text, head=head):
        raise RuntimeError(problems[-1])
    return {"head": head, "before": before, "set": True}


def signals(prbot, args, tell):
    out = {"reaction": None, "comment": None, "refused": {}, "off": []}
    if prbot.CFG["dry_run"]:
        return out | {"off": ["reaction", "comment"]}
    sign_in(prbot)
    me, issues = prbot.whoami(), f"repos/{prbot.REPO}/issues"
    reaction = args.reaction
    if not prbot.CFG.get("reaction"):
        reaction, out["off"] = None, ["reaction"]

    def own(kind):
        found = json.loads(prbot.run("gh", "api", "--paginate", f"{issues}/{args.number}/{kind}?per_page=100"))
        return [item for item in found if (item["user"] or {}).get("login") == me]

    def send(method, path, **data):
        return json.loads(prbot.run("gh", "api", "-X", method, f"{issues}/{path}", "--input", "-",
                                    stdin=json.dumps(data)))

    def delete(path):
        try:
            prbot.run("gh", "api", "-X", "DELETE", f"{issues}/{path}")
        except RuntimeError as e:
            if "HTTP 404" not in str(e):  # 404: it is gone already
                raise

    def react():
        there = {r["content"]: r["id"] for r in own("reactions") if r["content"] in REACTIONS}
        out["reaction"] = next(iter(there), None)
        for content in [c for c in there if c != reaction]:  # first, so that there are never two
            delete(f"{args.number}/reactions/{there.pop(content)}")
            out["reaction"] = next(iter(there), None)
        if reaction and not there:
            send("POST", f"{args.number}/reactions", content=reaction)
            out["reaction"] = reaction

    def explain():
        there = [c for c in own("comments") if LATE in c["body"]]
        note(there)
        while len(there) > bool(args.comment):  # more than one: the answer to an earlier call was lost
            delete(f"comments/{there[-1]['id']}")
            there.pop()
            note(there)
        body = f"{args.comment}\n\n{LATE}"
        if not args.comment or (there and there[0]["body"] == body):
            return
        note([send("PATCH", f"comments/{there[0]['id']}", body=body) if there
              else send("POST", f"{args.number}/comments", body=body)])

    def note(there):
        out["comment"] = {"id": there[0]["id"], "text": there[0]["body"].replace(LATE, "").strip()} if there else None

    for part, bring in (("reaction", react), ("comment", explain)):
        del out[part]  # not known until it was read
        try:
            bring()
        except RuntimeError as e:
            out["refused"][part] = str(e).strip()
    return out


def settings(prbot, args, tell):
    places = prbot.COMMON
    if os.environ.get("PRBOT_REPO"):
        prbot.DATA.mkdir(parents=True, exist_ok=True)
        if not prbot.repo_settings_fresh():
            try:
                sign_in(prbot)
            except Exception as e:  # the values of the last reading count, as in a review
                tell("log", text=f"{prbot.REPO_FILE} of {prbot.REPO} was not read: {e}", problem=True)
        places = prbot.places()
    shown = [*prbot.TEAM_KEYS, *(key for key in prbot.REPO_KEYS if key not in prbot.TEAM_KEYS), *APPROVAL, "skip_repos"]
    out = {}
    for key in shown:
        source = next((name for name in reversed(places) if key in places[name]), None)
        out[key] = {"value": places[source][key] if source else None, "source": source}
    return {"settings": out}


def limits(prbot, args, tell):
    out = {"five_hour": None, "week": None, "limit": None, "resets_at": None}
    prbot.tell = lambda event, **data: out.update(data) if event == "limits" else None
    try:
        prbot.ask_whether_it_works()
    except prbot.LimitReached as e:
        return {"answered": False, **out, "limit": e.limit, "resets_at": e.resets_at}
    return {"answered": True, **out}


def parse(argv):
    parser = argparse.ArgumentParser(prog="bridge.py")
    commands = parser.add_subparsers(required=True)

    def command(name, function, needs_repo=True):
        sub = commands.add_parser(name)
        sub.set_defaults(function=function, needs_repo=needs_repo)
        return sub

    command("repos", repos, needs_repo=False)
    command("select", select).add_argument("number", type=int, nargs="?")
    sub = command("run", run)
    sub.add_argument("number", type=int)
    sub.add_argument("--attempt", type=int, required=True)
    sub.add_argument("--asked", action="store_true")
    command("recover", recover).add_argument("number", type=int)
    sub = command("status", status)
    sub.add_argument("number", type=int)
    sub.add_argument("state", choices=["error", "pending"])
    sub.add_argument("text")
    sub.add_argument("--head")
    sub.add_argument("--always", action="store_true")
    sub = command("signals", signals)
    sub.add_argument("number", type=int)
    sub.add_argument("--reaction", choices=REACTIONS)
    sub.add_argument("--comment")
    command("settings", settings, needs_repo=False)
    command("limits", limits, needs_repo=False)
    args = parser.parse_args(argv)
    if args.needs_repo and not os.environ.get("PRBOT_REPO"):
        parser.error("PRBOT_REPO is not set")
    if args.function is run and args.attempt < 1:
        parser.error("--attempt starts at 1")
    return args


def error_of(e):
    code, text = getattr(e, "code", "failed"), str(e) or type(e).__name__
    if type(e).__name__ == "SignInRefused":
        code, text = "model_sign_in", f"The model refused the sign-in: {text}"
    elif type(e).__name__ == "LimitReached":
        return {"code": "limit", "text": f"The limit of the subscription is used up: {text}", "limit": e.limit,
                "resets_at": e.resets_at}
    elif isinstance(e, subprocess.TimeoutExpired):  # its own text holds the whole command
        text = f"{e.cmd[0]} gave no answer in {round(e.timeout / 60)} minutes"
    elif not isinstance(code, str):  # an error of HTTP has a number there
        code = "failed"
    return {"code": code, "text": text}


def main(argv, answer=None):
    """`answer` waits for the server and returns "go" or "stop"; without it stdin and TERM are used."""
    args = parse(argv)
    tell = Messages(sys.stdout)
    os.environ["GIT_TERMINAL_PROMPT"] = "0"
    try:
        with contextlib.redirect_stdout(sys.stderr):  # stdout is only for the messages
            if args.function is run:
                args.answer = answer or server_answers()
            import prbot
            prbot.tell = tell
            result = args.function(prbot, args, tell)
            if args.function is run and not answer:
                signal.signal(signal.SIGTERM, signal.SIG_IGN)  # the work is done: the result must come out whole
        tell("result", **result)
        return 0
    except Stop:
        final, code = ("stopped", {}), 3
    except BrokenPipeError:  # the server is gone
        return 1
    except Exception as e:
        final = "error", error_of(e) | ({"head": getattr(e, "head", None)} if args.function is run else {})
        code = 1
    with contextlib.suppress(BrokenPipeError):
        tell(final[0], **final[1])
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
