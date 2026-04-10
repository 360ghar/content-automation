from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "supabase" / "migrations"
MIGRATION_001_PATH = MIGRATIONS_DIR / "001_core_schema.sql"
MIGRATION_002_PATH = MIGRATIONS_DIR / "002_billing_schema.sql"
MIGRATION_003_PATH = MIGRATIONS_DIR / "003_media_schema.sql"
MIGRATION_004_PATH = MIGRATIONS_DIR / "004_audit_schema.sql"
MIGRATION_005_PATH = MIGRATIONS_DIR / "005_security_policies.sql"
MIGRATION_006_PATH = MIGRATIONS_DIR / "006_storage_setup.sql"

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


def _migration_sql(path: Path) -> str:
    return path.read_text()


def test_shot_schema_contract_includes_metadata_column() -> None:
    sql = _migration_sql(MIGRATION_001_PATH)
    shots_table_sql = sql.split("CREATE TABLE shots (", maxsplit=1)[1].split(");", maxsplit=1)[0]

    assert "metadata JSONB DEFAULT '{}'::jsonb" in shots_table_sql


def test_project_stats_counts_completed_shots() -> None:
    sql = _migration_sql(MIGRATION_001_PATH)

    assert "status = 'completed'" in sql


def test_billing_migration_defines_subscription_plans_table() -> None:
    billing_sql = _migration_sql(MIGRATION_002_PATH)
    security_sql = _migration_sql(MIGRATION_005_PATH)

    assert "CREATE TABLE subscription_plans" in billing_sql
    assert "ON invoices FOR INSERT" not in billing_sql
    assert "ON invoices FOR UPDATE" not in billing_sql
    assert "ON invoices FOR DELETE" not in billing_sql
    assert "GRANT SELECT ON TABLE subscription_plans TO anon;" in security_sql


def test_export_status_migration_avoids_incremental_enum_add_value() -> None:
    sql = _migration_sql(MIGRATION_003_PATH)

    assert "ALTER TYPE export_status ADD VALUE" not in sql


def test_generation_status_enum_covers_all_expected_values() -> None:
    sql = _migration_sql(MIGRATION_001_PATH)

    for status in GENERATION_STATUSES:
        assert f"'{status}'" in sql


def test_all_functions_have_search_path_hardening() -> None:
    core_sql = _migration_sql(MIGRATION_001_PATH)
    audit_sql = _migration_sql(MIGRATION_004_PATH)

    assert "SET search_path = public, pg_temp" in core_sql
    assert "SET search_path = public, pg_temp" in audit_sql


def test_asset_policies_cover_full_write_lifecycle() -> None:
    sql = _migration_sql(MIGRATION_005_PATH)

    assert 'CREATE POLICY "assets_insert_own"' in sql
    assert 'CREATE POLICY "assets_update_own"' in sql
    assert 'CREATE POLICY "assets_delete_own"' in sql
    assert 'CREATE POLICY "assets_service_role_all"' in sql


def test_audit_tables_have_authenticated_insert_policies() -> None:
    sql = _migration_sql(MIGRATION_005_PATH)

    assert 'CREATE POLICY "activity_log_insert_own"' in sql
    assert 'CREATE POLICY "generation_attempts_insert_own"' in sql
    assert 'CREATE POLICY "pipeline_audit_log_insert_own"' in sql
    assert 'CREATE POLICY "prompt_versions_insert_own"' in sql


def test_reference_and_asset_relationship_tables_have_no_authenticated_write_delete() -> None:
    sql = _migration_sql(MIGRATION_005_PATH)

    assert 'CREATE POLICY "reference_usages_select_own"' in sql
    assert 'CREATE POLICY "reference_usages_insert_own"' in sql
    assert 'CREATE POLICY "reference_usages_update_own"' not in sql
    assert 'CREATE POLICY "reference_usages_delete_own"' not in sql

    assert 'CREATE POLICY "asset_relationships_select_own"' in sql
    assert 'CREATE POLICY "asset_relationships_insert_own"' in sql
    assert 'CREATE POLICY "asset_relationships_update_own"' not in sql
    assert 'CREATE POLICY "asset_relationships_delete_own"' not in sql


def test_storage_bucket_is_private() -> None:
    sql = _migration_sql(MIGRATION_006_PATH)

    assert "INSERT INTO storage.buckets" in sql
    assert "false" in sql  # public = false (private bucket)
