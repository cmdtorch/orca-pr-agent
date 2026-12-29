"""Alembic runs this file for each command. The caller owns the connection and its transaction, see `migrate.py`."""
from alembic import context
from platform_api.db.models import Base

context.configure(connection=context.config.attributes["connection"], target_metadata=Base.metadata)
with context.begin_transaction():
    context.run_migrations()
