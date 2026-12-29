"""The real auto-review/bridge.py for the tests of the server: with real git, and with stub programs `gh` and `claude`.
GitHub and the repository come from tests/support.py of the reviewer."""
import json
import os
import socket
import sys
import threading
from pathlib import Path

import pytest
from platform_api.settings import load_settings

sys.path.append(str(Path(__file__).resolve().parents[3]))
from tests.support import Bot, answer, finding, stop_server  # noqa: E402
from tests.test_bridge import CLAUDE, GH, REFUSED  # noqa: E402

__all__ = ["REFUSED", "RealReviewer", "answer", "finding", "real_reviewer", "real_settings"]


class RealReviewer:
    """`bot` is the reviewer with its GitHub, and `pr` the open pull request 1 of `acme/shop`."""

    def __init__(self, folder):
        self.folder, self.after_publishing = folder, None
        self.pid, self.answer_file = folder / "claude.pid", folder / "claude.json"
        (folder / ".gitconfig").write_text(
            f'[user]\nname = Dev\nemail = dev@example.com\n[url "{folder}/github/"]\ninsteadOf = https://github.com/\n'
            "[gc]\nauto = 0\n[maintenance]\nauto = false\n")
        programs, address = folder / "bin", str(folder / "gh.socket")
        programs.mkdir()
        for name, text in (("gh", GH), ("claude", CLAUDE)):
            (programs / name).write_text(text.format(python=sys.executable, socket=address, pid=str(self.pid),
                                                     answer=str(self.answer_file)))
            (programs / name).chmod(0o755)
        self.environment = {"PATH": f"{programs}:{os.environ['PATH']}", "HOME": str(folder), "TMPDIR": str(folder),
                            "LANG": "C.UTF-8", "REVIEWER_PATH": str(folder / "auto-review" / "bridge.py")}
        self.bot = Bot(folder)
        self.bot.configure(server={"github_app": None})  # else it would sign in at the real GitHub
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(address)
        self.server.listen()
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()
        self.pr = self.bot.open_pr()

    def _serve(self):
        while True:
            try:
                connection, _ = self.server.accept()
            except OSError:
                return
            with connection, connection.makefile() as asked:
                command, stdin = json.load(asked)
                before = len(self.pr.reviews)
                try:
                    out = [self.bot.github.call(tuple(command), stdin), ""]
                except (RuntimeError, AssertionError) as error:
                    out = ["", str(error)]
                if len(self.pr.reviews) > before and self.after_publishing:
                    self.after_publishing()
                try:
                    connection.sendall(json.dumps(out).encode())
                except BrokenPipeError:  # the test has killed the reviewer
                    pass

    def answers(self, output):
        """What `claude` prints. Until then it works."""
        part = self.answer_file.with_suffix(".part")
        part.write_text(json.dumps(output))
        part.replace(self.answer_file)

    @property
    def statuses(self):
        return [(status.state, status.text) for status in self.pr.statuses]


@pytest.fixture
def real_reviewer(tmp_path, monkeypatch):
    """The real reviewer. Its programs are in the environment of the test, which a worker of the test gives on."""
    folder = tmp_path / "real"
    folder.mkdir()
    for name in ("GIT_DIR", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(folder))  # git of the test itself reads .gitconfig there
    reviewer = RealReviewer(folder)
    for name, value in reviewer.environment.items():
        monkeypatch.setenv(name, value)
    yield reviewer
    stop_server(reviewer.server, reviewer.thread)
    assert reviewer.bot.problems == [], "the reviewer did something the stubs do not know"


@pytest.fixture
def real_settings(environment, real_reviewer):
    """The settings of a server that uses the real reviewer."""
    return load_settings(environment | real_reviewer.environment)
