#!/usr/bin/python3
"""Dashboard of the PR review bot: statistics, the log and a few settings.

    python3 dashboard/server.py

It reads the bot's database (`auto-review/data/bot.db`) and writes only its table `settings`. It never talks to GitHub
itself. The button "Review now" starts the bot's own command `prbot.py review`. `dashboard` in `auto-review/config.local.json` sets where it listens:

    "dashboard": {"host": "127.0.0.1", "port": 8765, "password": ""}

A password is required for any host but 127.0.0.1. The user name is not checked.
"""
import base64
import hmac
import json
import sqlite3
import statistics
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "auto-review"))
import prbot  # noqa: E402  the bot's settings and the list of what a dashboard can change

CFG = {"host": "127.0.0.1", "port": 8765, "password": ""} | prbot.ALL.get("dashboard", {})
ISO = "%Y-%m-%dT%H:%M:%SZ"
# Shown in the settings form: key, label, lowest, highest.
FORM = [("max_parallel", "Reviews at one time", 1, 10), ("quiet_minutes", "Quiet minutes after a push", 0, 120),
        ("min_confidence", "Lowest confidence of a finding (0-10)", 0, 10), ("max_findings", "Most findings in a review", 1, 20)]


def rows(sql, *params):
    """Read-only query: a list of dicts. An empty list when there is no database yet."""
    try:
        con = sqlite3.connect(f"file:{prbot.DB}?mode=ro", uri=True, timeout=10)
    except sqlite3.Error:
        return []
    try:
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute(sql, params)]
    except sqlite3.Error:
        return []
    finally:
        con.close()


def hours(start, end):
    return (time.mktime(time.strptime(end, ISO)) - time.mktime(time.strptime(start, ISO))) / 3600


def median(values):
    return round(statistics.median(values), 1) if values else None


def data(repo, days):
    since = time.strftime(ISO, time.gmtime(time.time() - days * 86400))
    one = repo and repo != "all"
    where, args = ("and repo = ?", [repo]) if one else ("", [])
    reviews = rows(f"select * from reviews where at >= ? {where} order by at desc", since, *args)
    findings = rows(f"select f.*, r.repo, r.author, r.at from findings f join reviews r on r.id = f.review_id "
                    f"where r.at >= ? {where.replace('repo', 'r.repo')}", since, *args)
    prs = rows(f"select * from prs where (created_at >= ? or state = 'OPEN') {where}", since, *args)
    first = {(r["repo"], r["pr"]): r["at"] for r in rows("select repo, pr, min(at) at from reviews group by repo, pr")}
    last = {}
    for r in reversed(rows(f"select * from reviews where 1 = 1 {where} order by at desc", *args)):
        last[(r["repo"], r["pr"])] = r
    count = {}
    for f in findings:
        count[f["review_id"]] = count.get(f["review_id"], 0) + 1

    per_day = {}
    for r in reviews:
        per_day[r["at"][:10]] = per_day.get(r["at"][:10], 0) + 1
    day_list = [time.strftime("%Y-%m-%d", time.gmtime(time.time() - i * 86400)) for i in range(days - 1, -1, -1)]

    def tally(items, key, order=None):
        out = {}
        for item in items:
            out[item[key] or "none"] = out.get(item[key] or "none", 0) + 1
        names = order or sorted(out, key=out.get, reverse=True)
        return [{"name": n, "count": out.get(n, 0)} for n in names]

    def group(key):
        out = {}
        for r in reviews:
            g = out.setdefault(r[key] or "unknown", {"name": r[key] or "unknown", "reviews": 0, "prs": set(), "ready": 0,
                                                    "findings": 0, "critical": 0})
            g["reviews"] += 1
            g["prs"].add((r["repo"], r["pr"]))
            g["ready"] += bool(r["ready"])
            g["findings"] += count.get(r["id"], 0)
        for f in findings:
            if f["severity"] == "critical" and (f[key] or "unknown") in out:
                out[f[key] or "unknown"]["critical"] += 1
        for g in out.values():
            g["prs"] = len(g["prs"])
            g["open"] = sum(p["state"] == "OPEN" and (p[key] or "unknown") == g["name"] for p in prs)
        return sorted(out.values(), key=lambda g: -g["reviews"])

    waiting = []
    for p in prs:
        if p["state"] != "OPEN":
            continue
        r = last.get((p["repo"], p["pr"]))
        state = "Draft" if p["draft"] else "No review yet" if not r else "Ready" if r["ready"] else "Not ready"
        waiting.append({"repo": p["repo"], "pr": p["pr"], "title": p["title"], "author": p["author"], "state": state,
                        "age_hours": round(hours(p["created_at"], time.strftime(ISO, time.gmtime()))),
                        "url": r["url"] if r else f"https://github.com/{p['repo']}/pull/{p['pr']}"})
    return {
        "repos": [r["repo"] for r in rows("select distinct repo from prs union select distinct repo from reviews")],
        "tiles": {
            "reviews": len(reviews), "prs": len({(r["repo"], r["pr"]) for r in reviews}), "findings": len(findings),
            "ready_share": round(100 * sum(bool(r["ready"]) for r in reviews) / len(reviews)) if reviews else None,
            "first_review_hours": median([hours(p["created_at"], first[(p["repo"], p["pr"])]) for p in prs
                                          if (p["repo"], p["pr"]) in first and p["created_at"] >= since]),
            "merge_hours": median([hours(p["created_at"], p["merged_at"]) for p in prs if p["merged_at"]]),
            "review_seconds": median([r["seconds"] for r in reviews if r["seconds"]]),
        },
        "per_day": [{"day": d, "count": per_day.get(d, 0)} for d in day_list],
        "severity": tally(findings, "severity", ["critical", "major", "minor"]),
        "category": tally(findings, "category"),
        "by_repo": group("repo"), "by_author": group("author"),
        "waiting": sorted(waiting, key=lambda w: -w["age_hours"]),
        "recent": [{"at": r["at"], "repo": r["repo"], "pr": r["pr"], "author": r["author"], "risk": r["risk"],
                    "findings": count.get(r["id"], 0), "ready": bool(r["ready"]), "repeat": bool(r["repeat"]),
                    "url": r["url"]} for r in reviews[:50]],
        "log": rows(f"select at, repo, text from log where at >= ? {where} order by at desc limit 200", since, *args),
        "settings": [{"key": key, "label": label, "min": low, "max": high, "value": prbot.runtime().get(key, prbot.ALL.get(key))}
                     for key, label, low, high in FORM],
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "prbot-dashboard"

    def log_message(self, *args):
        pass

    def allowed(self):
        password = CFG["password"]
        if not password:
            return True
        try:
            kind, value = self.headers.get("Authorization", "").split(" ", 1)
            given = base64.b64decode(value).decode().split(":", 1)[1]
        except (ValueError, IndexError):
            given = ""
        return hmac.compare_digest(given.encode(), password.encode())

    def send(self, code, body, kind="application/json", extra=()):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        for name, value in [("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                            ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
                            ("Content-Security-Policy", "default-src 'self' 'unsafe-inline'"), *extra]:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def guard(self):
        if self.allowed():
            return True
        self.send(401, {"error": "password"}, extra=[("WWW-Authenticate", 'Basic realm="PR review bot"')])
        return False

    def do_GET(self):
        if not self.guard():
            return
        url = urlparse(self.path)
        if url.path == "/":
            self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/api/data":
            query = parse_qs(url.query)
            days = min(365, max(1, int(query.get("days", ["30"])[0]))) if query.get("days", ["30"])[0].isdigit() else 30
            self.send(200, data(query.get("repo", ["all"])[0], days))
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.guard():
            return
        # Only this page may change settings: a form on another site cannot send JSON with this header.
        path = urlparse(self.path).path
        if path not in ("/api/settings", "/api/review") or self.headers.get("X-Dashboard") != "1":
            return self.send(404, {"error": "not found"})
        if path == "/api/review":
            return self.review()
        try:
            sent = json.loads(self.rfile.read(min(10_000, int(self.headers.get("Content-Length", "0")))))
            limits = {key: (low, high) for key, _, low, high in FORM}
            changes = {key: value for key, value in sent.items()
                       if key in limits and type(value) is int and limits[key][0] <= value <= limits[key][1]}
        except (ValueError, AttributeError):
            return self.send(400, {"error": "wrong data"})
        if len(changes) != len(sent) or not changes:
            return self.send(400, {"error": "a value is out of range"})
        saved = prbot.db("insert into settings values (?, ?) on conflict (key) do update set value = excluded.value",
                         many=[(key, json.dumps(value)) for key, value in changes.items()])
        self.send(200 if saved is not None else 500, {"saved": changes} if saved is not None else {"error": "database"})


    def review(self):
        """Starts `prbot.py review` for one open pull request that the bot knows."""
        try:
            sent = json.loads(self.rfile.read(min(10_000, int(self.headers.get("Content-Length", "0")))))
            repo, number = sent["repo"], sent["pr"]
        except (ValueError, KeyError, TypeError):
            return self.send(400, {"error": "wrong data"})
        if type(number) is not int or not rows("select 1 from prs where repo = ? and pr = ? and state = 'OPEN'", repo, number):
            return self.send(400, {"error": "not an open pull request of this bot"})
        subprocess.Popen([sys.executable, str(HERE.parent / "auto-review" / "prbot.py"), "review", repo, str(number)],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        self.send(200, {"started": f"{repo}#{number}"})


if __name__ == "__main__":
    if CFG["host"] not in ("127.0.0.1", "localhost") and not CFG["password"]:
        sys.exit("set dashboard.password in config.local.json before listening on another host than 127.0.0.1")
    print(f"dashboard on http://{CFG['host']}:{CFG['port']}")
    ThreadingHTTPServer((CFG["host"], CFG["port"]), Handler).serve_forever()
