"""The structure of the database, and how an update changes it."""
from datetime import UTC, datetime
from textwrap import dedent

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.script import ScriptDirectory
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from platform_api.app import create_app
from platform_api.db import migrate, models
from platform_api.db.engine import new_engine
from platform_api.db.models import (Account, Attempt, PullRequest, PullRequestState, Repository, RepositorySetting,
                                    Review, ReviewState)
from real_reviewer import real_reviewer, real_settings  # noqa: F401
from sqlalchemy.orm import Session

FIRST_VERSION = "0001"
NOON = datetime(2026, 1, 10, 12, tzinfo=UTC)
PASSWORD = "password-of-anna"

STRUCTURE = {
    "columns": "SELECT table_name, column_name, data_type, character_maximum_length, is_nullable, column_default, "
               "is_identity FROM information_schema.columns WHERE table_schema = 'public'",
    "indexes": "SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'",
    "constraints": "SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) FROM pg_constraint "
                   "WHERE connamespace = 'public'::regnamespace",
}


def structure(engine):
    """Every column, index and constraint, without the table in which Alembic keeps the version."""
    with engine.connect() as connection:
        return {kind: {tuple(row) for row in connection.execute(sa.text(query)) if row[0] != "alembic_version"}
                for kind, query in STRUCTURE.items()}


def rows(engine):
    """Every row of every table, the version included."""
    tables = sa.MetaData()
    tables.reflect(engine)
    with engine.connect() as connection:
        return {name: sorted(map(repr, connection.execute(table.select()))) for name, table in tables.tables.items()}


@pytest.fixture
def empty_engine(empty_database_url):
    engine = new_engine(empty_database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def first_version(empty_engine):
    """A database of the first version with an account, a rule of a repository and a finished review. The rows are SQL
    and not models, because the models can belong to a later version."""
    with empty_engine.begin() as connection:
        command.upgrade(migrate.alembic_config(connection), FIRST_VERSION)
        for statement in [
            "INSERT INTO accounts (id, login, password_hash, created_at) VALUES (1, 'anna', :password, :noon)",
            "INSERT INTO repositories (id, name, is_on, installed_at) VALUES (1, 'acme/shop', true, :noon)",
            "INSERT INTO repository_settings (repository_id, key, value) VALUES (1, 'max_findings', '5')",
            "INSERT INTO pull_requests (id, repository_id, number, title, author, head_sha, draft, state, opened_at) "
            "VALUES (1, 1, 7, 'Add a basket', 'boris', 'abc123', false, 'open', :noon)",
            "INSERT INTO reviews (id, pull_request_id, head_sha, state, queued_at, attempt_count, status_pending, "
            "finished_at, published_at, ready, risk, summary, url, model, duration_seconds) VALUES (1, 1, 'abc123', "
            "'done', :noon, 1, false, :noon, :noon, false, 'low', 'Adds a basket.', 'https://github.com/r/1', 'opus', "
            "61.5)",
            "INSERT INTO attempts (id, review_id, number, started_at, finished_at) VALUES (1, 1, 1, :noon, :noon)",
            "INSERT INTO findings (id, review_id, severity, category, confidence, title, text, file, line, confirmed) "
            "VALUES (1, 1, 'major', 'bug', 9, 'Wrong sum', 'The tax is missing.', 'basket.py', 12, true)",
        ]:
            connection.execute(sa.text(statement), {"noon": NOON, "password": PasswordHasher().hash(PASSWORD)}
                               if ":password" in statement else {"noon": NOON} if ":noon" in statement else {})
    return empty_engine


@pytest.fixture
def add_migration(tmp_path, monkeypatch):
    """`add_migration("up_1", "op.execute(...)")`: the installed version has one more migration after all others."""
    monkeypatch.setattr(migrate, "VERSIONS", [*migrate.VERSIONS, tmp_path])

    def add(revision, body):
        before = ScriptDirectory.from_config(migrate.alembic_config()).get_current_head()
        (tmp_path / f"{revision}.py").write_text(dedent(f"""\
            import sqlalchemy as sa
            from alembic import op

            revision, down_revision = {revision!r}, {before!r}


            def upgrade():
                {body}
            """))
    return add


# @scenario installation :: Update
def test_an_update_keeps_the_data(first_version, add_migration, real_settings, clock):  # noqa: F811
    add_migration("up_1", "op.add_column('reviews', sa.Column('extra', sa.Text, nullable=False, server_default='new'))")
    add_migration("up_2", "op.alter_column('accounts', 'login', type_=sa.String(200))")

    migrate.migrate_or_exit(first_version)

    with Session(first_version) as session:
        account = session.scalars(sa.select(Account)).one()
        assert (account.login, account.blocked_at) == ("anna", None)
        assert PasswordHasher().verify(account.password_hash, PASSWORD)
        rule = session.scalars(sa.select(RepositorySetting)).one()
        assert (rule.repository.name, rule.repository.is_on) == ("acme/shop", True)
        assert (rule.key, rule.value) == ("max_findings", 5)
        review = session.scalars(sa.select(Review)).one()
        assert (review.pull_request.repository.name, review.pull_request.number, review.pull_request.title,
                review.head_sha) == ("acme/shop", 7, "Add a basket", "abc123")
        assert (review.state, review.ready, review.risk, review.summary, review.url, review.model,
                review.duration_seconds) == (ReviewState.DONE, False, "low", "Adds a basket.", "https://github.com/r/1",
                                             "opus", 61.5)
        assert (review.queued_at, review.published_at) == (NOON, NOON)
        assert [(a.number, a.started_at, a.error) for a in review.attempts] == [(1, NOON, None)]
        assert [(f.severity, f.category, f.confidence, f.title, f.text, f.file, f.line, f.confirmed)
                for f in review.findings] == [
            ("major", "bug", 9, "Wrong sum", "The tax is missing.", "basket.py", 12, True)]
        # The update really happened.
        assert session.scalar(sa.text("SELECT extra FROM reviews")) == "new"
        assert session.scalar(sa.text("SELECT version_num FROM alembic_version")) == "up_2"

    # The server of the new version uses the data.
    client = TestClient(create_app(real_settings, first_version, clock), base_url=real_settings.public_url,
                        headers={"Origin": real_settings.public_url})
    assert client.post("/api/v1/session", json={"login": "anna", "password": PASSWORD}).status_code == 200
    answer = client.get("/api/v1/repositories/acme/shop/settings")
    assert answer.status_code == 200, answer.text
    assert answer.json()["settings"]["max_findings"] == {
        "value": 5, "source": "team_repository", "team_value": 5, "read_only": False}
    answer = client.get("/api/v1/reviews/1")
    assert (answer.status_code, answer.json()) == (200, {
        "id": 1, "repository": "acme/shop", "number": 7, "title": "Add a basket", "author": "boris",
        "commit": "abc123", "url": "https://github.com/r/1", "state": "done", "queued_at": "2026-01-10T12:00:00Z",
        "finished_at": "2026-01-10T12:00:00Z", "published_at": "2026-01-10T12:00:00Z", "verdict": "not ready",
        "risk": "low", "summary": "Adds a basket.", "model": "opus", "duration_seconds": 61.5, "error": None,
        "note": None, "cancelled_by": None, "cancel_reason": None, "tokens": None,
        "findings": [{"severity": "major", "category": "bug", "confidence": 9, "confirmed": True, "title": "Wrong sum",
                      "text": "The tax is missing.", "file": "basket.py", "line": 12}],
        "attempts": [{"number": 1, "started_at": "2026-01-10T12:00:00Z", "finished_at": "2026-01-10T12:00:00Z",
                      "error": None, "steps": []}],
        "history": [{"id": 1, "number": 1, "state": "done", "verdict": "not ready", "findings": 1, "commit": "abc123",
                     "queued_at": "2026-01-10T12:00:00Z"}], "history_tokens": None})


# @scenario installation :: Change of the database fails
def test_a_failed_update_leaves_the_database_as_it_was(first_version, add_migration, capsys):
    before = structure(first_version), rows(first_version)
    add_migration("up_1", "op.execute(\"UPDATE accounts SET login = 'changed'\"); op.drop_table('findings')")
    add_migration("up_2", "op.execute(\"SELECT 'secret-of-the-test' FROM table_that_is_missing\")")

    with pytest.raises(SystemExit) as stop:
        migrate.migrate_or_exit(first_version, "secret-of-the-test")

    assert stop.value.code == 1
    output = capsys.readouterr().err
    assert output.startswith("The server does not start. The change of the database failed: ")
    assert 'relation "table_that_is_missing" does not exist' in output
    assert "SELECT '***' FROM" in output and "secret-of-the-test" not in output
    assert (structure(first_version), rows(first_version)) == before


def test_a_database_of_a_newer_version_stops_the_start(first_version, capsys):
    with first_version.begin() as connection:
        connection.execute(sa.text("UPDATE alembic_version SET version_num = 'from_the_future'"))
    with pytest.raises(SystemExit) as stop:
        migrate.migrate_or_exit(first_version)
    assert stop.value.code == 1
    assert "from_the_future" in capsys.readouterr().err


def test_the_migrations_and_the_models_give_the_same_structure(empty_engine):
    migrate.migrate(empty_engine)
    migrated = structure(empty_engine)
    with empty_engine.begin() as connection:
        connection.execute(sa.text("DROP SCHEMA public CASCADE"))
        connection.execute(sa.text("CREATE SCHEMA public"))
        models.Base.metadata.create_all(connection)
    assert migrated == structure(empty_engine)
    assert {row[0] for row in migrated["columns"]} == set(models.Base.metadata.tables)


def test_the_data_of_the_interface_is_added_empty(first_version):
    """An update from the first version: tokens, limits and signals of the time before it are unknown."""
    before = rows(first_version)

    migrate.migrate(first_version)

    tables = sa.MetaData()
    tables.reflect(first_version)
    added = {
        "reviews": {"requested_by": None, "late_status": None},
        "attempts": {"tokens": None},
        "pull_requests": {"reaction": None, "late_comment_id": None, "late_comment": None},
    }
    with first_version.connect() as connection:
        for name, columns in added.items():
            row = connection.execute(tables.tables[name].select()).mappings().one()
            assert {column: row.get(column, "missing") for column in columns} == columns
            old = tuple(value for column, value in row.items() if column not in columns)
            assert [repr(old)] == before[name]
    assert "max_parallel" in tables.tables["worker_heartbeat"].columns
    after = rows(first_version)
    assert (after["subscription_limits"], after["limit_weeks"]) == ([], [])


def test_the_data_of_the_interface_can_be_taken_back(first_version):
    before = structure(first_version), rows(first_version)
    migrate.migrate(first_version)
    with first_version.begin() as connection:
        assert connection.scalar(sa.text("SELECT version_num FROM alembic_version")) != FIRST_VERSION
        command.downgrade(migrate.alembic_config(connection), FIRST_VERSION)
    assert (structure(first_version), rows(first_version)) == before


def test_a_second_start_changes_nothing(first_version):
    migrate.migrate(first_version)
    before = structure(first_version), rows(first_version)
    migrate.migrate(first_version)
    assert (structure(first_version), rows(first_version)) == before


def test_the_worker_waits_for_the_current_version(first_version, add_migration, postgres_url):
    """The database refuses connections, then has the earlier version, then the current one."""
    add_migration("up_1", "op.execute('SELECT 1')")
    server = sa.create_engine(postgres_url, isolation_level="AUTOCOMMIT")
    name = first_version.url.database

    def allow_connections(allowed):
        with server.connect() as connection:
            connection.execute(sa.text(f"ALTER DATABASE {name} ALLOW_CONNECTIONS {allowed}"))

    steps = iter([lambda: allow_connections(True), lambda: None, lambda: migrate.migrate(first_version)])
    pauses = []

    def pause(seconds):
        pauses.append(seconds)
        next(steps)()

    first_version.dispose()
    allow_connections(False)
    migrate.wait_for_current_version(first_version, pause)
    server.dispose()
    assert pauses == [1, 1, 1]
    with first_version.connect() as connection:
        assert connection.scalar(sa.text("SELECT version_num FROM alembic_version")) == "up_1"


@pytest.fixture
def pull_request(session):
    pull_request = PullRequest(repository=Repository(name="acme/shop", installed_at=NOON), number=7,
                               title="Add a basket", author="boris", head_sha="abc123", opened_at=NOON)
    session.add(pull_request)
    session.commit()
    return pull_request


def test_the_values_of_new_rows(session, pull_request):
    review = Review(pull_request=pull_request, head_sha="abc123", queued_at=NOON)
    session.add(review)
    session.commit()
    assert (review.state, review.attempt_count, review.status_pending) == (ReviewState.WAITING, 0, False)
    assert (review.requested_at, review.not_before, review.claimed_at, review.publishing_at) == (None,) * 4
    assert (pull_request.state, pull_request.draft) == (PullRequestState.OPEN, False)
    assert (pull_request.repository.is_on, pull_request.repository.removed_at) == (True, None)


def test_the_numbers_of_github_comments_and_unknown_reset_times_can_be_saved(session, pull_request):
    pull_request.reaction = models.Reaction.EYES
    pull_request.late_comment_id = 3_700_000_000  # GitHub is beyond the 32 bits of an integer
    session.add(models.SubscriptionLimit(name=models.LimitName.OTHER, used_percent=100, reported_at=NOON))
    session.commit()
    assert session.execute(sa.text("SELECT reaction, late_comment_id FROM pull_requests")).one() == (
        "eyes", 3_700_000_000)
    assert session.execute(sa.text("SELECT name, used_percent, resets_at, reported_at, reported FROM "
                                   "subscription_limits")).one() == ("other", 100, None, NOON, False)


@pytest.mark.parametrize("state", [ReviewState.WAITING, ReviewState.RUNNING])
def test_one_review_of_a_pull_request_waits_and_one_runs(session, pull_request, state):
    def add(state):
        session.add(Review(pull_request=pull_request, head_sha="abc123", queued_at=NOON, state=state))
        session.commit()

    for other in ReviewState:  # one of each state is allowed, and any number of finished ones
        add(other)
    for finished in (ReviewState.DONE, ReviewState.FAILED, ReviewState.CANCELLED):
        add(finished)
    with pytest.raises(sa.exc.IntegrityError, match=f"uq_reviews_{state}"):
        add(state)


def test_a_login_exists_once_in_any_letter_case(session):
    session.add(Account(login="anna", password_hash="x", created_at=NOON))
    session.commit()
    session.add(Account(login="Anna", password_hash="x", created_at=NOON))
    with pytest.raises(sa.exc.IntegrityError, match="uq_accounts_login"):
        session.commit()


def test_an_unknown_state_is_refused(session, pull_request):
    with pytest.raises(sa.exc.IntegrityError, match="ck_reviews_state"):
        session.execute(sa.text("INSERT INTO reviews (pull_request_id, head_sha, state, queued_at, attempt_count, "
                                "status_pending) VALUES (:id, 'abc123', 'lost', now(), 0, false)"),
                        {"id": pull_request.id})


def test_the_database_gives_times_in_utc(session):
    assert session.scalar(sa.text("SHOW timezone")) == "UTC"


def test_an_error_of_the_database_shows_no_values(session, pull_request):
    session.add(Attempt(review_id=404, number=1, started_at=NOON, error="private text"))
    with pytest.raises(sa.exc.IntegrityError) as error:
        session.commit()
    assert "private text" not in str(error.value)


@pytest.mark.parametrize("run", [1, 2])
def test_each_test_starts_with_an_empty_database(session, run):
    assert session.scalars(sa.select(Account)).all() == []
    session.add(Account(login="anna", password_hash="x", created_at=NOON))
    session.commit()
