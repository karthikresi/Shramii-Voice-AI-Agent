import pytest

from app.database.postgres import PostgresStore, PostgresStoreError


def test_configured_postgres_failure_is_explicit_and_never_uses_json_fallback():
    def broken_connection():
        raise RuntimeError("sensitive connection detail")

    store = PostgresStore(
        use_mock=False,
        database_url="configured",
        connection_factory=broken_connection,
    )

    with pytest.raises(PostgresStoreError) as error:
        store.list_customers()

    assert "sensitive connection detail" not in str(error.value)
    assert store.health_check()["status"] == "unavailable"


def test_unconfigured_postgres_fails_closed_when_mock_mode_is_disabled():
    store = PostgresStore(use_mock=False, database_url="")

    assert store.health_check()["status"] == "not_configured"
    with pytest.raises(PostgresStoreError, match="DATABASE_URL is not configured"):
        store.list_customers()
