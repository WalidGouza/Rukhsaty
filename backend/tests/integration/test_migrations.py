from sqlalchemy import create_engine, inspect

from tests.conftest import run_alembic

CORE_TABLES = {
    "organization",
    "user",
    "employee",
    "department",
    "role_assignment",
    "revoked_session",
    "audit_log",
    "public_holiday",
    "leave_type",
    "leave_balance_entry",
    "leave_request",
    "account_link",
}


def _tables(url: str) -> set[str]:
    engine = create_engine(url)
    try:
        return set(inspect(engine).get_table_names()) - {"alembic_version"}
    finally:
        engine.dispose()


def test_upgrade_from_empty_and_downgrade_back_to_empty(test_database_url):
    run_alembic(test_database_url, "downgrade", "base")
    assert _tables(test_database_url) == set()

    run_alembic(test_database_url, "upgrade", "head")
    assert _tables(test_database_url) == CORE_TABLES

    run_alembic(test_database_url, "downgrade", "base")
    assert _tables(test_database_url) == set()

    # Leave the schema in place for the other integration tests
    run_alembic(test_database_url, "upgrade", "head")


def test_every_table_has_uuid_primary_key_and_utc_timestamps(migrated_engine):
    inspector = inspect(migrated_engine)
    for table in CORE_TABLES:
        columns = {c["name"]: c for c in inspector.get_columns(table)}
        assert inspector.get_pk_constraint(table)["constrained_columns"] == ["id"], table
        assert str(columns["id"]["type"]) == "UUID", table
        for ts in ("created_at", "updated_at"):
            assert columns[ts]["type"].timezone is True, f"{table}.{ts}"
            assert columns[ts]["nullable"] is False, f"{table}.{ts}"


def test_br_gen_01_every_business_table_has_organization_id(migrated_engine):
    inspector = inspect(migrated_engine)
    for table in CORE_TABLES - {"organization"}:
        columns = {c["name"]: c for c in inspector.get_columns(table)}
        assert "organization_id" in columns, table
        assert columns["organization_id"]["nullable"] is False, table
        fks = inspector.get_foreign_keys(table)
        assert any(
            fk["constrained_columns"] == ["organization_id"]
            and fk["referred_table"] == "organization"
            for fk in fks
        ), table
