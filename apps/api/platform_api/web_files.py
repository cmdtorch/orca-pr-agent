"""The web interface: ready files, which everybody gets. They hold no data of the product."""
from pathlib import Path

from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse
from starlette.types import ASGIApp, Receive, Scope, Send

# The pages show titles and findings, which are texts of other people. A script in one of them must not run.
POLICY = {"Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'"}
ASSETS = "/assets/"


def is_open(method: str, path: str) -> bool:
    """Whether a request needs no session, because its answer holds no data: the pages, and the health check. `path` is
    decoded. Every address under /api/ is closed, also one that does not exist."""
    return method in ("GET", "HEAD") and path != "/api" and not path.startswith(("/api/", "/webhooks/"))


def add_web_files(app: FastAPI, folder: Path) -> None:
    """Answers the requests that no route takes. A route for all paths would also take the wrong methods of the API."""
    app.router.default = WebFiles(folder.resolve(), app.router.default)


class WebFiles:
    def __init__(self, folder: Path, not_found: ASGIApp):
        self.folder = folder
        self.not_found = not_found

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope["path"]
        answer = None
        if scope["type"] == "http" and is_open(scope["method"], path) and not path.startswith("/health/"):
            answer = await run_in_threadpool(self.answer, path)
        await (answer or self.not_found)(scope, receive, send)

    def answer(self, path: str) -> FileResponse | None:
        """A file of the build, or the page for every other address: its script knows the addresses of the sections.
        The name of a file under /assets/ changes with its content, so a browser can keep it."""
        is_asset = path.startswith(ASSETS)
        folder = self.folder / "assets" if is_asset else self.folder
        name = path.removeprefix(ASSETS) if is_asset else "index.html"
        try:  # a name can hold `..`, and characters or a length that no file can have
            file = (folder / name).resolve()
            if not file.is_relative_to(folder) or not file.is_file():
                return None
        except (OSError, ValueError):
            return None
        cache = "public, max-age=31536000, immutable" if is_asset else "no-cache"
        return FileResponse(file, headers=POLICY | {"Cache-Control": cache})
