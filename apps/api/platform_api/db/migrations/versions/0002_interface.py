"""The data of the interface: who asked, tokens, limits of the subscription and what GitHub shows.

The way back loses the new data: the tokens, the limits and the history of the weeks.
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"

TIME = sa.DateTime(timezone=True)


def upgrade():
    op.add_column("reviews", sa.Column("requested_by", sa.Text))
    op.add_column("reviews", sa.Column("late_status", sa.Text))
    op.add_column("attempts", sa.Column("tokens", sa.Integer))
    op.add_column("worker_heartbeat", sa.Column("max_parallel", sa.Integer))

    op.add_column("pull_requests", sa.Column("reaction", sa.String(20)))
    op.create_check_constraint(op.f("ck_pull_requests_reaction"), "pull_requests", "reaction IN ('eyes', 'rocket')")
    op.add_column("pull_requests", sa.Column("late_comment_id", sa.BigInteger))
    op.add_column("pull_requests", sa.Column("late_comment", sa.Text))

    op.create_table("subscription_limits",
        sa.Column("name", sa.String(20), nullable=False),
        sa.Column("used_percent", sa.Integer, nullable=False),
        sa.Column("resets_at", TIME),
        sa.Column("reported_at", TIME, nullable=False),
        sa.Column("reported", sa.Boolean, nullable=False),
        sa.CheckConstraint("name IN ('five_hour', 'week', 'other')", name=op.f("ck_subscription_limits_name")),
        sa.PrimaryKeyConstraint("name", name="pk_subscription_limits")
    )

    op.create_table("limit_weeks",
        sa.Column("resets_at", TIME, nullable=False),
        sa.Column("used_percent", sa.Integer, nullable=False),
        sa.PrimaryKeyConstraint("resets_at", name="pk_limit_weeks")
    )


def downgrade():
    op.drop_table("limit_weeks")
    op.drop_table("subscription_limits")
    op.drop_column("pull_requests", "late_comment")
    op.drop_column("pull_requests", "late_comment_id")
    op.drop_column("pull_requests", "reaction")  # its check goes with it
    op.drop_column("worker_heartbeat", "max_parallel")
    op.drop_column("attempts", "tokens")
    op.drop_column("reviews", "late_status")
    op.drop_column("reviews", "requested_by")
