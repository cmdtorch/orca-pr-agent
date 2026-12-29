"""Starts `auto-review/bridge.py` and reads its messages. Its docstring is the contract.

    bridge = Bridge(settings)
    found = await bridge.call("select", 7, repository="acme/shop", team=team)   # the final message, or BridgeError
    found = asyncio.run(bridge.call("settings"))                                # in a route of the API (a plain `def`)

`team` is what `records.team_settings` gives.
"""
import asyncio
import json
import os
import signal
import sys
import tempfile
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any

from ..settings import Settings

type Message = dict[str, Any]

FINAL = ("result", "error", "stopped")
# What the reviewer, `claude`, `gh` and `git` need. The other variables hold secrets of the server: `claude` works on
# foreign code and must not inherit them.
PASSED_ON = ("PATH", "HOME", "LANG", "LC_ALL", "TZ", "TMPDIR", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy",
             "http_proxy", "no_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR", "NODE_EXTRA_CA_CERTS",
             "DISABLE_AUTOUPDATER")
LONGEST_LINE = 2 ** 24  # bytes; a result with many findings is one line


class BridgeError(Exception):
    """The command failed. `code` is one of the codes of bridge.py."""

    def __init__(self, code: str, text: str):
        super().__init__(text)
        self.code = code


class Bridge:
    def __init__(self, settings: Settings, environ: Mapping[str, str] = os.environ, kill_after: float = 5):
        self.path, self.data, self.kill_after = settings.reviewer_path, settings.reviewer_data, kill_after
        self.environment = {name: environ[name] for name in PASSED_ON if name in environ} | {
            "GITHUB_APP_ID": settings.github_app_id,
            "GITHUB_APP_KEY_FILE": str(settings.github_app_key_file.resolve()),
            "CLAUDE_CODE_OAUTH_TOKEN": settings.model_token}

    async def call(self, *args: object, repository: str | None = None, team: Mapping[str, Any] | None = None,
                   timeout: float = 120, listen: Callable[[Message], None] = lambda message: None) -> Message:
        """Runs one command to its end and gives its result. `listen` gets each message of progress."""
        async with self.start(*args, repository=repository, team=team) as process:
            try:
                async with asyncio.timeout(timeout):
                    async for message in process.messages():
                        if message["event"] not in FINAL:
                            listen(message)
            except TimeoutError:
                text = f"The reviewer gave no answer to `{args[0]}` in {timeout} seconds"
                raise BridgeError("failed", text) from None
        if message["event"] != "result":
            raise BridgeError(message["code"], message["text"])
        return message

    @asynccontextmanager
    async def start(self, *args: object, repository: str | None = None,
                    team: Mapping[str, Any] | None = None) -> AsyncIterator["Process"]:
        """A command that runs. At the end of the block its process and the programs that it started have ended."""
        with tempfile.TemporaryDirectory(prefix="review-") as folder:  # only this user can read it
            environment = dict(self.environment)
            if repository:
                environment["PRBOT_REPO"] = repository
                if self.data:
                    environment["PRBOT_DATA"] = str(self.data.resolve() / repository.replace("/", "__"))
            if team is not None:
                file = Path(folder) / "team-settings.json"
                file.write_text(json.dumps(team))
                environment["PRBOT_TEAM_SETTINGS"] = str(file)
            process = Process(await asyncio.create_subprocess_exec(
                sys.executable, str(self.path), *map(str, args), env=environment, stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, limit=LONGEST_LINE,
                start_new_session=True), self.kill_after)
            try:
                yield process
            finally:
                await process.end()


class Process:
    """A running command. `stdin` stays open: when the server dies, the reviewer sees its end and stops."""

    def __init__(self, process: asyncio.subprocess.Process, kill_after: float):
        self._process, self._kill_after, self._kill = process, kill_after, None
        self._errors = asyncio.create_task(process.stderr.read())

    async def messages(self) -> AsyncIterator[Message]:
        """All messages. The last one is always a final one: a process that ended without it gives an error."""
        final = False
        try:
            async for line in self._process.stdout:
                message = json.loads(line)
                final = message["event"] in FINAL
                yield message
        except ValueError as error:  # no JSON, or a line that is too long
            text = f"The reviewer gave an answer that is not valid: {error}"
            yield {"event": "error", "code": "failed", "text": text}
            return
        if not final:
            code, errors = await self._process.wait(), await self._errors
            details = errors.decode(errors="replace").strip()[-1000:]
            yield {"event": "error", "code": "failed", "text":
                   f"The reviewer ended without an answer (exit code {code})" + (f": {details}" if details else "")}

    async def answer(self, text: str) -> None:
        """The answer to the question of the reviewer."""
        with suppress(ConnectionError):  # it has ended: `messages` tells it
            self._process.stdin.write(f"{text}\n".encode())
            await self._process.stdin.drain()

    def stop(self) -> None:
        """TERM to the reviewer and to its programs, and later KILL. It does not wait: `messages` comes to its end."""
        if not self._kill:
            self._signal(signal.SIGTERM)
            self._kill = asyncio.get_running_loop().call_later(self._kill_after, self._signal, signal.SIGKILL)

    async def end(self) -> None:
        try:
            if self._process.returncode is None:
                self.stop()
                await self._process.wait()
        finally:
            if self._kill:
                self._kill.cancel()
            self._signal(signal.SIGKILL)  # what the reviewer left behind when it crashed
            self._process.stdin.close()
            await self._errors

    def _signal(self, number: signal.Signals) -> None:
        with suppress(ProcessLookupError):
            os.killpg(self._process.pid, number)
