from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "supabase" / "migrations"
MIGRATION_009_PATH = MIGRATIONS_DIR / "009_security_and_contract_hardening.sql"
MIGRATION_011_PATH = MIGRATIONS_DIR / "011_audit_and_function_hardening.sql"

GENERATION_STATUSES = (
    "pending",
    "pending_approval",
    "running",
    "paused",
    "generating",
    "processing",
    "complete",
    "completed",
    "approved",
    "rejected",
    "regenerating",
    "cancelled",
    "failed",
)

FUNCTION_SEARCH_PATH_SIGNATURES = (
    "public.get_project_stats(uuid)",
    "public.log_activity(uuid,text,public.activity_category,text,jsonb)",
    "public.log_pipeline_event(uuid,text,integer,jsonb)",
    "public.handle_new_user()",
    "public.get_user_subscription(uuid)",
    "public.get_user_usage_stats(uuid)",
    "public.get_generation_stats(uuid)",
    "public.log_generation_attempt(uuid,uuid,text,integer,text,text,jsonb,text,text)",
    "public.log_pipeline_audit(uuid,integer,text,text,jsonb,jsonb,double precision,text)",
)


def _migration_sql(path: Path) -> str:
    return path.read_text()


def test_export_status_migration_drops_default_before_casting_to_enum() -> None:
    sql = _migration_sql(MIGRATION_009_PATH)

    drop_default = "ALTER COLUMN status DROP DEFAULT"
    cast_to_enum = "ALTER COLUMN status TYPE export_status"

    assert drop_default in sql
    assert sql.index(drop_default) < sql.index(cast_to_enum)


def test_export_status_migration_avoids_incremental_enum_add_value() -> None:
    sql = _migration_sql(MIGRATION_009_PATH)

    assert "ALTER TYPE export_status ADD VALUE" not in sql


def test_export_status_migration_covers_generation_status_contract() -> None:
    sql = _migration_sql(MIGRATION_009_PATH)

    for status in GENERATION_STATUSES:
        assert f"'{status}'" in sql


def test_function_hardening_migration_avoids_invalid_alter_function_if_exists() -> None:
    sql = _migration_sql(MIGRATION_011_PATH)

    assert "ALTER FUNCTION IF EXISTS" not in sql


def test_function_hardening_migration_uses_conditional_regprocedure_lookup() -> None:
    sql = _migration_sql(MIGRATION_011_PATH)

    assert "DO $$" in sql
    assert "to_regprocedure(" in sql
    assert "SET search_path = public, pg_temp" in sql


def test_function_hardening_migration_covers_expected_signatures() -> None:
    sql = _migration_sql(MIGRATION_011_PATH)

    for signature in FUNCTION_SEARCH_PATH_SIGNATURES:
        assert f"'{signature}'" in sql
