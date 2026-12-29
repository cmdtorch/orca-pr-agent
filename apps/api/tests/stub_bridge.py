"""Stands in for auto-review/bridge.py and follows its contract. `worker_support.Reviewer` puts a copy into a folder of
the test and steers it with files there. It uses only the standard library, and it finds its files next to itself."""
import argparse
import json
import os
import queue
import signal
import sys
import threading
import time
from pathlib import Path

HOME = Path(__file__).resolve().parent
REPOSITORY = os.environ.get("PRBOT_REPO", "")
FOLDER = REPOSITORY.replace("/", "__")
BOT = "the bot"
PULL = ("number", "title", "author", "head", "draft", "state", "url", "created_at", "merged_at", "closed_at",
        "reviewed", "skipped", "selected")


class Stop(BaseException):
    pass


class Problem(Exception):
    def __init__(self, code, text, **more):
        super().__init__(text)
        self.code, self.more = code, more


def read(name, default=None):
    path = HOME / name
    return json.loads(path.read_text()) if path.exists() else default


def write(name, value):
    path = HOME / name
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{os.getpid()}")
    part.write_text(json.dumps(value))
    part.replace(path)


def add(name, value):
    with (HOME / name).open("a") as file:
        file.write(json.dumps(value) + "\n")


def lines(name):
    path = HOME / name
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def tell(event, **data):
    print(json.dumps({"event": event, **data}), flush=True)


def gate(name):
    """The test can hold the reviewer here."""
    hold = HOME / f"hold-{name}"
    if hold.exists():
        (HOME / f"reached-{name}").touch()
        while hold.exists():
            time.sleep(0.01)


def set_status(head, state, text):
    add("statuses.jsonl", [head, state, text])
    tell("status", state=state, head=head)


def status_of(head):
    return next((state for sha, state, _ in reversed(lines("statuses.jsonl")) if sha == head), None)


def published(review):
    state = "success" if review["verdict"] == "ready" else "failure"
    if status_of(review["head"]) != state:
        set_status(review["head"], state, "The verdict")
    return {"outcome": "published", **review}


def reviews():
    return [review for repository, number, review in lines("reviews.jsonl") if repository == REPOSITORY
            and number == ARGS.number]


def earlier_attempt(head):
    new = reviews()[read(f"before/{FOLDER}-{ARGS.number}.json", 0):]
    return next((published(review) for review in reversed(new) if review["head"] == head), None)


def pull():
    found = read(f"pulls/{FOLDER}/{ARGS.number}.json")
    if not found:
        raise Problem("not_found", f"{ARGS.number} is not a pull request of {REPOSITORY}")
    return found


def run():
    gate("start")
    pr = pull()
    head = ARGS.head = pr["head"]
    tell("pull_request", pull_request={key: pr[key] for key in PULL})
    if ARGS.attempt == 1:
        write(f"before/{FOLDER}-{ARGS.number}.json", len(reviews()))
    elif found := earlier_attempt(head):
        return found
    if pr["state"] != "OPEN":
        return {"outcome": "closed", "head": head}
    if pr["skipped"] and not ARGS.asked:
        return {"outcome": "skipped", "head": head}
    tell("log", text=f"#{ARGS.number} start", problem=False)
    failure = pr["failures"].pop(0) if pr["failures"] else {}
    report = pr["reports"].pop(0) if pr["reports"] else {}
    write(f"pulls/{FOLDER}/{ARGS.number}.json", pr)

    def fail(place):
        if failure.get("at") != place:
            return
        if failure["code"] == "crash":
            print(failure["text"], file=sys.stderr, flush=True)
            os._exit(9)
        tell("log", text=f"#{ARGS.number} FAILED: {failure['text']}", problem=True)
        if failure["code"] == "limit":
            raise Problem("limit", failure["text"], limit=failure["limit"], resets_at=failure["resets_at"])
        if ARGS.attempt >= 3:
            set_status(head, "error", "The review failed")
        raise Problem(failure["code"], failure["text"])

    fail("start")
    tell("step", name="code ready")
    if pr["unchanged"] and not ARGS.asked:
        return {"outcome": "unchanged", "head": head, "url": reviews()[-1]["url"],
                "note": "Only the base branch was merged in"}
    set_status(head, "pending", "Review in progress")
    tell("step", name="reviewer asked")
    add("asked.jsonl", [REPOSITORY, ARGS.number])
    gate("asked")
    if report.get("limits"):
        tell("limits", **report["limits"])
    if report.get("tokens") is not None:
        tell("tokens", tokens=report["tokens"])
    fail("asked")
    tell("step", name="reviewer answered")
    if read("dry-run"):
        return {"outcome": "dry_run", "head": head}
    tell("publishing")
    if ANSWERS.get() != "go":
        raise Stop
    number = len(lines("reviews.jsonl")) + 1
    review = {"head": head, "url": f"https://github.com/{REPOSITORY}/pull/{ARGS.number}#r{number}",
              "published_at": "2026-01-10T12:03:00Z", "approved": False, "model": "opus", "verdict": "ready",
              "risk": "low", "summary": "A greeting", "findings": []} | pr["review"]
    add("reviews.jsonl", [REPOSITORY, ARGS.number, review])
    gate("published")
    fail("published")
    tell("step", name="published")
    return published(review)


def recover():
    head = read(f"pulls/{FOLDER}/{ARGS.number}.json")["head"]
    return earlier_attempt(head) or {"outcome": "none", "head": head}


def status():
    gate("status")
    if read("dry-run"):
        return {"head": ARGS.head, "before": None, "set": False}
    before = status_of(ARGS.head)
    if ARGS.state == "error" and not ARGS.always and before != "pending":
        return {"head": ARGS.head, "before": before, "set": False}
    set_status(ARGS.head, ARGS.state, ARGS.text)
    return {"head": ARGS.head, "before": before, "set": True}


def signals():
    """Each pull request has one file for its reactions, its comments and what the bot `changed`: so a test that sees a
    change sees its entry too. The worker never runs two calls for one."""
    gate("signals")
    out = {"reaction": None, "comment": None, "refused": {}, "off": []}
    if read("dry-run"):
        return out | {"off": ["reaction", "comment"]}
    file = f"signals/{FOLDER}-{ARGS.number}.json"
    github, wanted = read(file, {"reactions": [], "comments": [], "changed": []}), ARGS.reaction
    if read("settings.json", {}).get("reaction") == "":
        wanted, out["off"] = None, ["reaction"]

    def own(kind):
        return [item for item in github[kind] if item["user"] == BOT]

    def ask(what, change):
        """One request to GitHub. The test can refuse it, also when GitHub has done it."""
        refused = read(f"refused-{what}.json")
        if not refused or refused["done"]:
            change()
            github["changed"].append(what)
            write(file, github)
        if refused:
            raise Problem("failed", refused["text"])

    def react():
        if refused := read("refused-reactions.json"):
            raise Problem("failed", refused["text"])
        there = own("reactions")
        out["reaction"] = there[0]["content"] if there else None
        for item in [item for item in there if item["content"] != wanted]:
            ask(f"delete {item['content']}", lambda item=item: github["reactions"].remove(item))
            out["reaction"] = None
        if wanted and out["reaction"] != wanted:
            ask(wanted, lambda: github["reactions"].append({"user": BOT, "content": wanted}))
            out["reaction"] = wanted

    def explain():
        def note():
            out["comment"] = next(({"id": item["id"], "text": item["text"]} for item in own("comments")), None)

        note()
        if not ARGS.comment:
            for item in own("comments"):
                ask("delete comment", lambda item=item: github["comments"].remove(item))
        elif not own("comments"):
            # More than 32 bits, as the numbers of GitHub
            number = 5_000_000_000 + 1000 * ARGS.number + len(github["changed"])
            ask("comment", lambda: github["comments"].append({"id": number, "user": BOT, "text": ARGS.comment}))
        elif own("comments")[0]["text"] != ARGS.comment:
            ask("change comment", lambda: own("comments")[0].update(text=ARGS.comment))
        note()

    for part, bring in (("reaction", react), ("comment", explain)):
        del out[part]
        try:
            bring()
        except Problem as problem:
            out["refused"][part] = str(problem)
    return out


def settings():
    """The values of the test count as the common settings of the server. The ones of the team leads are stronger."""
    gate("settings")
    places = {"config": {"max_parallel": 2, "skip_repos": []} | read("settings.json", {}),
              "team_common": TEAM.get("common", {}), "team_repository": TEAM.get("repository", {})}
    return {"settings": {key: {"value": value, "source": place}
                         for place, values in places.items() for key, value in values.items()}}


def limits():
    """The answer that the test gave to `Reviewer.limits`."""
    gate("limits")
    if not (found := read("limits.json")):
        raise Problem("failed", "The model did not answer")
    return found


def select():
    paths = (HOME / "pulls" / FOLDER).glob("*.json")
    found = [pull()] if ARGS.number else sorted((read(path) for path in paths), key=lambda pr: pr["number"])
    gate("select-one" if ARGS.number else "select")  # what GitHub said is older than what happens now
    for pr in found:
        pr["skipped"] = pr["skipped"] or not pr["reviewed"] and pr["created_at"] < TEAM.get("since", "")
        pr["selected"] = (pr["selected"] and pr["state"] == "OPEN" and not pr["skipped"]
                          and pr["reviewed"] != pr["head"])
    return {"quiet_minutes": read("settings.json", {}).get("quiet_minutes", 1),
            "pull_requests": [{key: pr[key] for key in PULL} for pr in found if ARGS.number or pr["state"] == "OPEN"]}


def repos():
    """It gives no answer until the test says which repositories there are. So the first sweep of a worker changes
    nothing in the tests that are not about it."""
    while (found := read("repositories.json")) is None:
        time.sleep(0.01)
    gate("repos")
    return {"repositories": found}


def listen():
    text = sys.stdin.readline().strip()
    if text == "go":
        ANSWERS.put("go")
    else:
        os.kill(os.getpid(), signal.SIGTERM)


def stop(*_):
    raise Stop


parser = argparse.ArgumentParser()
parser.add_argument("command", choices=["repos", "select", "run", "recover", "status", "signals", "settings", "limits"])
parser.add_argument("number", type=int, nargs="?")
parser.add_argument("state", nargs="?")
parser.add_argument("text", nargs="?")
parser.add_argument("--attempt", type=int)
parser.add_argument("--asked", action="store_true")
parser.add_argument("--head")
parser.add_argument("--always", action="store_true")
parser.add_argument("--reaction", choices=["eyes", "rocket"])
parser.add_argument("--comment")
ARGS = parser.parse_args()
TEAM = json.loads(Path(os.environ["PRBOT_TEAM_SETTINGS"]).read_text()) if os.environ.get("PRBOT_TEAM_SETTINGS") else {}
ANSWERS = queue.SimpleQueue()
add("calls.jsonl", {"args": sys.argv[1:], "environment": dict(os.environ), "team": TEAM, "pid": os.getpid()})
if ARGS.command in ("signals", "status"):
    add("at-once.jsonl", [REPOSITORY, ARGS.number, 1])
try:
    if ARGS.command == "run":
        signal.signal(signal.SIGTERM, signal.SIG_IGN if (HOME / "ignores-term").exists() else stop)
        threading.Thread(target=listen, daemon=True).start()
    for broken in (HOME / f"broken-{ARGS.command}", HOME / f"broken-{ARGS.command}-{FOLDER}"):
        if broken.exists():
            raise Problem("failed", broken.read_text())
    final, code = {"event": "result", **globals()[ARGS.command]()}, 0
except Stop:
    final, code = {"event": "stopped"}, 3
except Problem as problem:
    final, code = {"event": "error", "code": problem.code, "text": str(problem), "head": ARGS.head, **problem.more}, 1
if ARGS.command in ("signals", "status"):
    add("at-once.jsonl", [REPOSITORY, ARGS.number, -1])
tell(**final)
sys.stdout.flush()
os._exit(code)
