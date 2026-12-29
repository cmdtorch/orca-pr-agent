"""The fixtures of `conftest.py` work without Docker and without a running service."""
from datetime import UTC, datetime

import pytest
import redis
import sqlalchemy as sa
from conftest import new_database
from platform_api.db.engine import new_engine
from platform_api.db.migrate import is_current


def test_one_row_in_postgresql(database_url):
    engine = sa.create_engine(database_url)
    with engine.connect() as connection:  # no commit: the shared database stays as it was
        connection.execute(sa.text("CREATE TABLE example (id int, name text)"))
        connection.execute(sa.text("INSERT INTO example VALUES (1, 'first')"))
        assert connection.execute(sa.text("SELECT id, name FROM example")).all() == [(1, "first")]
    engine.dispose()


def test_a_database_is_removed_at_the_end(postgres_url):
    with new_database(postgres_url) as url:
        assert url.database != postgres_url.database
    engine = sa.create_engine(url)
    with pytest.raises(sa.exc.OperationalError, match="does not exist"):
        engine.connect()


def test_the_settings_lead_to_the_database_with_the_current_structure(settings):
    engine = new_engine(settings.database_url)
    assert is_current(engine)
    engine.dispose()


def test_one_key_in_redis(redis_url):
    client = redis.Redis.from_url(redis_url, decode_responses=True)
    client.set("example", "first")
    assert client.get("example") == "first"
    client.close()


def test_the_clock_moves_only_by_hand(clock):
    assert clock() == clock() == datetime(2026, 1, 10, 12, tzinfo=UTC)
    clock.advance(minutes=5)
    assert clock() == datetime(2026, 1, 10, 12, 5, tzinfo=UTC)
