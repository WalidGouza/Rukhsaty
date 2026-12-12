from sqlalchemy import create_engine, inspect, text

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
    "delegation",
    "notification",
    "leave_document",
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


def test_holidays_saved_before_the_calendar_become_its_defaults(test_database_url):
    run_alembic(test_database_url, "downgrade", "base")
    run_alembic(test_database_url, "upgrade", "eaccdf8afefc")
    engine = create_engine(test_database_url)
    with engine.begin() as c:
        c.execute(text("INSERT INTO organization (id, name) VALUES (gen_random_uuid(), 'Test')"))
        for day, name in (
            ("2027-07-30", "Fête du Trône"),
            ("2027-03-10", "Aïd al-Fitr (date estimée, à vérifier)"),
            ("2027-03-11", "Aïd al-Fitr (date estimée, à vérifier)"),
            ("2027-12-25", "Noël"),
        ):
            c.execute(
                text(
                    "INSERT INTO public_holiday (id, organization_id, date, name)"
                    " SELECT gen_random_uuid(), id, :day, :name FROM organization"
                ),
                {"day": day, "name": name},
            )
    run_alembic(test_database_url, "upgrade", "head")
    with engine.connect() as c:
        rows = c.execute(
            text("SELECT name, days, series, estimated FROM public_holiday ORDER BY date")
        ).all()
    engine.dispose()
    assert rows == [
        ("Aïd al-Fitr", 2, "eid_al_fitr", True),
        ("Fête du Trône", 1, "throne_day", False),
        ("Noël", 1, None, False),
    ]
    run_alembic(test_database_url, "downgrade", "base")  # leaves no data behind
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
