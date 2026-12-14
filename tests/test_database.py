import pytest

from flexpay import database


def test_azure_sql_connect_retries_while_database_resumes(monkeypatch):
    attempts = 0
    expected_connection = object()

    def connect(*args, **kwargs):
        nonlocal attempts
        attempts += 1

        if attempts < 3:
            raise RuntimeError(
                "Azure SQL error 40613: database is not currently available"
            )

        return expected_connection

    sleeps = []
    monkeypatch.setattr(database.time, "sleep", sleeps.append)

    result = database._connect_with_azure_sql_retry(
        connect,
        ["connection-string"],
        {"timeout": 120},
    )

    assert result is expected_connection
    assert attempts == 3
    assert sleeps == [5, 5]


def test_azure_sql_connect_does_not_retry_other_errors(monkeypatch):
    attempts = 0

    def connect(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        raise RuntimeError("Azure SQL error 18456: login failed")

    monkeypatch.setattr(
        database.time,
        "sleep",
        lambda delay: pytest.fail(f"unexpected retry delay: {delay}"),
    )

    with pytest.raises(RuntimeError, match="18456"):
        database._connect_with_azure_sql_retry(
            connect,
            ["connection-string"],
            {},
        )

    assert attempts == 1


def test_azure_sql_connect_stops_after_the_attempt_limit(monkeypatch):
    attempts = 0

    def connect(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        raise RuntimeError("Azure SQL error 40613: database is not currently available")

    sleeps = []
    monkeypatch.setattr(database, "AZURE_SQL_CONNECT_ATTEMPTS", 3)
    monkeypatch.setattr(database, "AZURE_SQL_RETRY_SECONDS", 0)
    monkeypatch.setattr(database.time, "sleep", sleeps.append)

    with pytest.raises(RuntimeError, match="40613"):
        database._connect_with_azure_sql_retry(
            connect,
            ["connection-string"],
            {},
        )

    assert attempts == 3
    assert sleeps == [0, 0]
