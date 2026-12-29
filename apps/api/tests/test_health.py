"""`GET /health`: whether the database, the queue and the worker work."""
import dataclasses
import socket
import time

import pytest
from fastapi.testclient import TestClient
from platform_api import health
from platform_api.app import create_app
from platform_api.db.engine import new_engine
from platform_api.db.models import WorkerHeartbeat


def answer_of(app):
    """Without a session and without an `Origin`, as a monitoring program asks."""
    answer = TestClient(app).get("/health")
    return answer.status_code, answer.json()


def parts(database="ok", queue="ok", worker="ok"):
    return {"database": database, "queue": queue, "worker": worker}


@pytest.fixture
def heartbeat(session, clock):
    """The worker has just given a sign of life."""
    session.add(WorkerHeartbeat(id=1, at=clock()))
    session.commit()


@pytest.fixture
def silent(tmp_path):
    """The path of a server that takes a connection and never answers. The name is the one PostgreSQL uses."""
    path = tmp_path / ".s.PGSQL.5432"
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(str(path))
        server.listen()
        yield path


@pytest.fixture
def app_with_database(settings, engine, clock):
    """`app_with_database(folder)`: the server with a PostgreSQL that has its socket in this folder."""
    engines = []

    def app(folder):
        engines.append(new_engine(engine.url.update_query_dict({"host": str(folder)})))
        return create_app(settings, engines[-1], clock)

    yield app
    for engine in engines:
        engine.dispose()


# @scenario installation :: Everything works
def test_everything_works(app, heartbeat):
    assert answer_of(app) == (200, parts())


# @scenario installation :: Worker does not run
def test_the_worker_does_not_run(app, heartbeat, clock):
    clock.advance(minutes=1, seconds=59)
    assert answer_of(app) == (200, parts())
    clock.advance(seconds=1)
    assert answer_of(app) == (503, parts(worker="failed"))


def test_the_worker_has_never_run(app, engine):
    assert answer_of(app) == (503, parts(worker="failed"))


# @scenario installation :: Database does not answer
def test_the_database_does_not_answer(app_with_database, heartbeat, tmp_path):
    """Then nobody knows about the worker, because its signs of life are in the database."""
    assert answer_of(app_with_database(tmp_path)) == (503, parts(database="failed", worker="failed"))


# @scenario installation :: Database does not answer
def test_the_database_hangs(app_with_database, heartbeat, silent, monkeypatch):
    monkeypatch.setattr(health, "LONGEST_CHECK", 0.3)
    start = time.monotonic()
    assert answer_of(app_with_database(silent.parent)) == (503, parts(database="failed", worker="failed"))
    assert time.monotonic() - start < 3


def test_the_queue_does_not_answer(settings, engine, clock, heartbeat, tmp_path):
    settings = dataclasses.replace(settings, redis_url=f"unix://{tmp_path}/nothing")
    assert answer_of(create_app(settings, engine, clock)) == (503, parts(queue="failed"))


def test_the_queue_hangs(settings, engine, clock, heartbeat, silent, monkeypatch):
    monkeypatch.setattr(health, "LONGEST_CHECK", 0.3)
    settings = dataclasses.replace(settings, redis_url=f"unix://{silent}")
    start = time.monotonic()
    assert answer_of(create_app(settings, engine, clock)) == (503, parts(queue="failed"))
    assert time.monotonic() - start < 3
