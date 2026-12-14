"""The shared database: the connection, the base of every table, and money.

Owner: Raul (database setup). Every module imports what it needs from here and
nobody creates another engine:

- `Base`: the class every table inherits from.
- `Money`: the column type of every amount of money. A `Decimal` in Python,
  whole cents in the database. Name the column `<name>_cents`:

      amount: Mapped[Decimal] = mapped_column("amount_cents", Money)

- `SessionDep`: the database session of one request, for the endpoints:

      def list_items(session: SessionDep) -> list[ItemOut]: ...
"""

import logging
import time
from collections.abc import Iterator
from decimal import Decimal
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Integer, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.types import TypeDecorator

from flexpay.config import DATABASE_URL

logger = logging.getLogger(__name__)

AZURE_SQL_RESUME_ERROR = "40613"
AZURE_SQL_CONNECT_ATTEMPTS = 12
AZURE_SQL_RETRY_SECONDS = 5


class Base(DeclarativeBase):
    """The common base of the tables of every module."""


class Money(TypeDecorator):
    """An amount of money: a Decimal in Python, a whole number of cents in the
    database. A float or a fraction of a cent is refused, never rounded."""

    impl = Integer
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, float):
            raise TypeError(f"money is a Decimal, never a float: {value!r}")
        cents = Decimal(value) * 100
        if cents != cents.to_integral_value():
            raise ValueError(f"{value} has fractions of a cent")
        return int(cents)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return Decimal(value).scaleb(-2)


def _connect_with_azure_sql_retry(connect, cargs, cparams):
    """Open a DBAPI connection, retrying while serverless Azure SQL resumes."""
    for attempt in range(1, AZURE_SQL_CONNECT_ATTEMPTS + 1):
        try:
            return connect(*cargs, **cparams)
        except Exception as error:
            is_resume_error = AZURE_SQL_RESUME_ERROR in str(error)
            final_attempt = attempt == AZURE_SQL_CONNECT_ATTEMPTS

            if not is_resume_error or final_attempt:
                raise

            logger.warning(
                "Azure SQL is resuming (%s); retrying connection in %s seconds "
                "(attempt %s/%s)",
                AZURE_SQL_RESUME_ERROR,
                AZURE_SQL_RETRY_SECONDS,
                attempt,
                AZURE_SQL_CONNECT_ATTEMPTS,
            )
            time.sleep(AZURE_SQL_RETRY_SECONDS)

    raise RuntimeError("unreachable")


is_sqlite = DATABASE_URL.startswith("sqlite")
is_mssql_pyodbc = DATABASE_URL.startswith("mssql+pyodbc")

if is_mssql_pyodbc:
    # pyodbc otherwise keeps a second, process-wide connection pool in addition
    # to SQLAlchemy's pool. Disable it before the first connection is opened so
    # an idle API does not keep hidden Azure SQL sessions alive.
    import pyodbc

    pyodbc.pooling = False

# FastAPI may use a session in a different thread from the one that opened it.
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if is_sqlite else {},
    pool_pre_ping=True,
)

if is_mssql_pyodbc:

    @event.listens_for(engine, "do_connect")
    def retry_azure_sql_connection(dialect, connection_record, cargs, cparams):
        """Retry new connections while a paused Azure SQL database resumes."""
        del connection_record
        return _connect_with_azure_sql_retry(
            dialect.dbapi.connect,
            cargs,
            cparams,
        )


if is_sqlite:

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        """SQLite checks foreign keys only when asked to, once per connection."""
        dbapi_connection.execute("PRAGMA foreign_keys = ON")


def create_tables() -> None:
    """Creates the tables that don't exist yet. Existing tables are not changed."""
    Base.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    """One database session per request, closed when the response is sent."""
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
