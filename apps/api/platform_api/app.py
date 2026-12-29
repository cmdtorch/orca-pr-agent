"""The assembly of the API. A new section adds its router to `ROUTERS`: the sign-in and the check of the `Origin` hold
for it without any more code, because `AccessControl` stands before all routes."""
import sqlalchemy as sa
from fastapi import FastAPI

from . import health
from .access import routes as access
from .access.control import AccessControl
from .clock import Clock, utc_now
from .limits_api import routes as limits_api
from .queue_api import routes as queue_api
from .records import routes as records
from .settings import Settings
from .settings_api import routes as settings_api
from .statistics import routes as statistics
from .triggers import webhook
from .web import add_error_handlers
from .web_files import add_web_files

ROUTERS = [
    access.router,
    webhook.router,
    queue_api.router,
    settings_api.router,
    records.router,
    statistics.router,
    limits_api.router,
    health.router,
]


def create_app(settings: Settings, engine: sa.Engine, clock: Clock = utc_now) -> FastAPI:
    app = FastAPI(title="Review platform", openapi_url="/api/v1/openapi.json", docs_url=None, redoc_url=None,
                  redirect_slashes=False)
    app.state.settings, app.state.engine, app.state.clock = settings, engine, clock
    app.add_middleware(AccessControl, engine=engine, clock=clock, public_url=settings.public_url)
    add_error_handlers(app)
    for router in ROUTERS:
        app.include_router(router)
    add_web_files(app, settings.web_files)
    return app
