"""The connection to PostgreSQL."""
import sqlalchemy as sa


def new_engine(url: sa.URL) -> sa.Engine:
    """The engine of one process: `new_engine(settings.database_url)`. Use it with `sqlalchemy.orm.Session(engine)`."""
    return sa.create_engine(
        url,
        connect_args={"options": "-c timezone=utc", "connect_timeout": 5},  # times are read, and days counted, in UTC
        pool_pre_ping=True,  # a restart of PostgreSQL costs no failed request
        hide_parameters=True,  # the text of an error never holds a password hash or a private text
    )
