"""The check before every route, also before the ones that do not exist."""
import sqlalchemy as sa
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send

from ..clock import Clock
from ..web import error_answer
from ..web_files import is_open
from .sign_in import COOKIE, use_session

WEBHOOK = "/webhooks/github"  # its signature protects it
WITHOUT_SESSION = {("POST", "/api/v1/session"), ("POST", WEBHOOK)}
READING = {"GET", "HEAD", "OPTIONS"}


class AccessControl:
    def __init__(self, app: ASGIApp, engine: sa.Engine, clock: Clock, public_url: str):
        self.app = app
        self.engine = engine
        self.clock = clock
        self.public_url = public_url

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        if scope["type"] != "http":  # a WebSocket: the product has none, so nothing checks its session
            return await send({"type": "websocket.close", "code": 1008})
        request = Request(scope)
        refusal = await self.refusal(request)
        await (refusal or self.app)(scope, receive, send)

    async def refusal(self, request: Request):
        """The answer to a request that must not reach its route."""
        path = request.scope["path"]
        if (request.method, path) not in WITHOUT_SESSION and not is_open(request.method, path):
            token = request.cookies.get(COOKIE)
            signed_in = token and await run_in_threadpool(use_session, self.engine, self.clock, token)
            if not signed_in:
                return error_answer(401, "Sign in first")
            request.state.signed_in = signed_in
        if (request.method not in READING and path != WEBHOOK
                and request.headers.get("origin") != self.public_url):
            return error_answer(403, "The request came from another site")
        return None
