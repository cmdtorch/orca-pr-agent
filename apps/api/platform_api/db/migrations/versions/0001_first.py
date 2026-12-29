"""The first structure. Its content stays as it is after a release: a change is a new migration."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001"
down_revision = None

TIME = sa.DateTime(timezone=True)


def upgrade():
    op.create_table("accounts",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("login", sa.Text, nullable=False),
        sa.Column("password_hash", sa.Text, nullable=False),
        sa.Column("created_at", TIME, nullable=False),
        sa.Column("blocked_at", TIME),
        sa.Column("last_sign_in_at", TIME),
        sa.PrimaryKeyConstraint("id", name="pk_accounts")
    )
    op.create_index("uq_accounts_login", "accounts", [sa.literal_column("lower(login)")], unique=True)

    op.create_table("common_settings",
        sa.Column("key", sa.Text, nullable=False),
        sa.Column("value", JSONB, nullable=False),
        sa.PrimaryKeyConstraint("key", name="pk_common_settings")
    )

    op.create_table("github_events",
        sa.Column("delivery_id", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("payload", sa.JSON, nullable=False),
        sa.Column("received_at", TIME, nullable=False),
        sa.Column("handled_at", TIME),
        sa.PrimaryKeyConstraint("delivery_id", name="pk_github_events")
    )
    op.create_index("ix_github_events_unhandled", "github_events", ["received_at"],
                    postgresql_where=sa.text("handled_at IS NULL"))

    op.create_table("repositories",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("is_on", sa.Boolean, nullable=False),
        sa.Column("installed_at", TIME, nullable=False),
        sa.Column("removed_at", TIME),
        sa.PrimaryKeyConstraint("id", name="pk_repositories"),
        sa.UniqueConstraint("name", name="uq_repositories_name")
    )

    op.create_table("sign_in_failures",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("login", sa.Text, nullable=False),
        sa.Column("failed_at", TIME, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_sign_in_failures")
    )
    op.create_index("ix_sign_in_failures_login_failed_at", "sign_in_failures", ["login", "failed_at"])

    op.create_table("worker_heartbeat",
        sa.Column("id", sa.Integer, autoincrement=False, nullable=False),
        sa.Column("at", TIME, nullable=False),
        sa.CheckConstraint("id = 1", name=op.f("ck_worker_heartbeat_one_row")),
        sa.PrimaryKeyConstraint("id", name="pk_worker_heartbeat")
    )

    op.create_table("log",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("at", TIME, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("problem", sa.Boolean, nullable=False),
        sa.Column("login", sa.Text),
        sa.Column("repository_id", sa.Integer),
        sa.Column("pull_request_number", sa.Integer),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.id"], name="fk_log_repository_id"),
        sa.PrimaryKeyConstraint("id", name="pk_log")
    )
    op.create_index("ix_log_at", "log", ["at"])
    op.create_index("ix_log_repository_id_at", "log", ["repository_id", "at"])

    op.create_table("pull_requests",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("repository_id", sa.Integer, nullable=False),
        sa.Column("number", sa.Integer, nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("author", sa.Text),
        sa.Column("head_sha", sa.Text, nullable=False),
        sa.Column("draft", sa.Boolean, nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("opened_at", TIME, nullable=False),
        sa.Column("merged_at", TIME),
        sa.Column("closed_at", TIME),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.id"], name="fk_pull_requests_repository_id"),
        sa.CheckConstraint("state IN ('open', 'merged', 'closed')", name=op.f("ck_pull_requests_state")),
        sa.PrimaryKeyConstraint("id", name="pk_pull_requests"),
        sa.UniqueConstraint("repository_id", "number", name="uq_pull_requests_repository_id_number")
    )

    op.create_table("repository_settings",
        sa.Column("repository_id", sa.Integer, nullable=False),
        sa.Column("key", sa.Text, nullable=False),
        sa.Column("value", JSONB, nullable=False),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.id"], name="fk_repository_settings_repository_id"),
        sa.PrimaryKeyConstraint("repository_id", "key", name="pk_repository_settings")
    )

    op.create_table("sessions",
        sa.Column("token_hash", sa.Text, nullable=False),
        sa.Column("account_id", sa.Integer, nullable=False),
        sa.Column("created_at", TIME, nullable=False),
        sa.Column("last_used_at", TIME, nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], name="fk_sessions_account_id"),
        sa.PrimaryKeyConstraint("token_hash", name="pk_sessions")
    )
    op.create_index("ix_sessions_account_id", "sessions", ["account_id"])

    op.create_table("reviews",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("pull_request_id", sa.Integer, nullable=False),
        sa.Column("head_sha", sa.Text, nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("queued_at", TIME, nullable=False),
        sa.Column("requested_at", TIME),
        sa.Column("not_before", TIME),
        sa.Column("attempt_count", sa.Integer, nullable=False),
        sa.Column("claimed_at", TIME),
        sa.Column("heartbeat_at", TIME),
        sa.Column("publishing_at", TIME),
        sa.Column("cancel_requested_at", TIME),
        sa.Column("status_pending", sa.Boolean, nullable=False),
        sa.Column("finished_at", TIME),
        sa.Column("error", sa.Text),
        sa.Column("cancelled_by", sa.Text),
        sa.Column("cancel_reason", sa.Text),
        sa.Column("note", sa.Text),
        sa.Column("published_at", TIME),
        sa.Column("url", sa.Text),
        sa.Column("ready", sa.Boolean),
        sa.Column("risk", sa.Text),
        sa.Column("summary", sa.Text),
        sa.Column("model", sa.Text),
        sa.Column("duration_seconds", sa.Double),
        sa.ForeignKeyConstraint(["pull_request_id"], ["pull_requests.id"], name="fk_reviews_pull_request_id"),
        sa.CheckConstraint("state IN ('waiting', 'running', 'done', 'failed', 'cancelled')",
                           name=op.f("ck_reviews_state")),
        sa.PrimaryKeyConstraint("id", name="pk_reviews")
    )
    op.create_index("ix_reviews_published_at", "reviews", ["published_at"])
    op.create_index("ix_reviews_pull_request_id", "reviews", ["pull_request_id"])
    op.create_index("ix_reviews_queued_at", "reviews", ["queued_at"])
    op.create_index("uq_reviews_running", "reviews", ["pull_request_id"], unique=True,
                    postgresql_where=sa.text("state = 'running'"))
    op.create_index("uq_reviews_waiting", "reviews", ["pull_request_id"], unique=True,
                    postgresql_where=sa.text("state = 'waiting'"))

    op.create_table("attempts",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("review_id", sa.Integer, nullable=False),
        sa.Column("number", sa.Integer, nullable=False),
        sa.Column("started_at", TIME, nullable=False),
        sa.Column("finished_at", TIME),
        sa.Column("error", sa.Text),
        sa.ForeignKeyConstraint(["review_id"], ["reviews.id"], name="fk_attempts_review_id"),
        sa.PrimaryKeyConstraint("id", name="pk_attempts"),
        sa.UniqueConstraint("review_id", "number", name="uq_attempts_review_id_number")
    )

    op.create_table("findings",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("review_id", sa.Integer, nullable=False),
        sa.Column("severity", sa.Text, nullable=False),
        sa.Column("category", sa.Text, nullable=False),
        sa.Column("confidence", sa.Integer, nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("file", sa.Text, nullable=False),
        sa.Column("line", sa.Integer, nullable=False),
        sa.Column("confirmed", sa.Boolean, nullable=False),
        sa.ForeignKeyConstraint(["review_id"], ["reviews.id"], name="fk_findings_review_id"),
        sa.PrimaryKeyConstraint("id", name="pk_findings")
    )
    op.create_index("ix_findings_review_id", "findings", ["review_id"])

    op.create_table("steps",
        sa.Column("attempt_id", sa.Integer, nullable=False),
        sa.Column("name", sa.String(20), nullable=False),
        sa.Column("at", TIME, nullable=False),
        sa.ForeignKeyConstraint(["attempt_id"], ["attempts.id"], name="fk_steps_attempt_id"),
        sa.CheckConstraint("name IN ('code ready', 'reviewer asked', 'reviewer answered', 'published')",
                           name=op.f("ck_steps_name")),
        sa.PrimaryKeyConstraint("attempt_id", "name", name="pk_steps")
    )
