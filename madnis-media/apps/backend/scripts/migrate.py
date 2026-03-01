#!/usr/bin/env python3
"""
Database migration script for Supabase PostgreSQL.

Uses:
  - SUPABASE_URL (to derive project ref)
  - SUPABASE_DB_PASSWORD
  - SUPABASE_DB_REGION (optional, auto-detected if not set)

Usage:
    python scripts/migrate.py up      # Run all pending migrations
    python scripts/migrate.py status  # Show migration status
    python scripts/migrate.py reset   # Clear migrations table (dangerous!)

Note: If direct DB connection fails, run migrations via Supabase SQL Editor instead.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
from pathlib import Path

import asyncpg
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

MIGRATIONS_DIR = Path(__file__).parent.parent.parent.parent / "supabase" / "migrations"
MIGRATIONS_TABLE = "schema_migrations"

COMMON_REGIONS = [
    "us-east-1",
    "us-west-1",
    "eu-west-1",
    "eu-west-2",
    "eu-central-1",
    "ap-southeast-1",
    "ap-northeast-1",
]


def get_env_vars() -> tuple[str, str, str | None]:
    """Get required environment variables."""
    supabase_url = os.environ.get("SUPABASE_URL", "")
    db_password = os.environ.get("SUPABASE_DB_PASSWORD", "")
    db_region = os.environ.get("SUPABASE_DB_REGION")

    if not supabase_url:
        print("ERROR: SUPABASE_URL environment variable is required")
        sys.exit(1)
    if not db_password:
        print("ERROR: SUPABASE_DB_PASSWORD environment variable is required")
        sys.exit(1)

    return supabase_url, db_password, db_region


def derive_project_ref(supabase_url: str) -> str:
    """Extract project ref from SUPABASE_URL.

    Example: https://xyzabc.supabase.co -> xyzabc
    """
    match = re.search(r"https://([a-zA-Z0-9]+)\.supabase\.co", supabase_url)
    if not match:
        print(f"ERROR: Could not derive project ref from SUPABASE_URL: {supabase_url}")
        sys.exit(1)
    return match.group(1)


def build_pooler_connection_string(project_ref: str, db_password: str, region: str) -> str:
    """Build pooler PostgreSQL connection string.

    Pooler: postgresql://postgres.[REF]:[PASSWORD]@aws-0-[REGION].pooler.supabase.com:6543/postgres
    """
    return f"postgresql://postgres.{project_ref}:{db_password}@aws-0-{region}.pooler.supabase.com:6543/postgres"


async def try_connect(conn_str: str) -> asyncpg.Connection | None:
    """Try to connect, return connection or None."""
    try:
        conn = await asyncio.wait_for(asyncpg.connect(conn_str), timeout=5.0)
        return conn
    except Exception:
        return None


async def get_connection() -> asyncpg.Connection:
    """Create database connection with auto-detection."""
    supabase_url, db_password, db_region = get_env_vars()
    project_ref = derive_project_ref(supabase_url)

    if db_region:
        conn_str = build_pooler_connection_string(project_ref, db_password, db_region)
        print(f"Connecting to {db_region} pooler...")
        try:
            conn = await asyncpg.connect(conn_str)
            return conn
        except Exception as e:
            print(f"ERROR: Failed to connect to {db_region} pooler: {e}")
            sys.exit(1)

    print("Auto-detecting region...")
    for region in COMMON_REGIONS:
        conn_str = build_pooler_connection_string(project_ref, db_password, region)
        print(f"  Trying {region}...", end=" ", flush=True)
        conn = await try_connect(conn_str)
        if conn:
            print("✓")
            print(f"\nConnected to {region} pooler.")
            print(f"Tip: Set SUPABASE_DB_REGION={region} to skip auto-detection.")
            return conn
        print("✗")

    print("\nERROR: Could not connect to any region.")
    print("Please set SUPABASE_DB_REGION to your project's region.")
    print("Common regions: us-east-1, eu-west-1, ap-southeast-1")
    sys.exit(1)


async def ensure_migrations_table(conn: asyncpg.Connection) -> None:
    """Create migrations tracking table if it doesn't exist."""
    await conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {MIGRATIONS_TABLE} (
            version TEXT PRIMARY KEY,
            applied_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)


def get_migration_files() -> list[Path]:
    """Get sorted list of migration SQL files."""
    if not MIGRATIONS_DIR.exists():
        print(f"ERROR: Migrations directory not found: {MIGRATIONS_DIR}")
        sys.exit(1)

    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    return files


async def get_applied_migrations(conn: asyncpg.Connection) -> set[str]:
    """Get set of already applied migration versions."""
    rows = await conn.fetch(f"SELECT version FROM {MIGRATIONS_TABLE}")
    return {row["version"] for row in rows}


async def run_migration(conn: asyncpg.Connection, migration_file: Path) -> None:
    """Run a single migration file."""
    version = migration_file.stem
    sql_content = migration_file.read_text()

    print(f"Applying migration: {version}...")

    try:
        async with conn.transaction():
            await conn.execute(sql_content)
            await conn.execute(
                f"INSERT INTO {MIGRATIONS_TABLE} (version) VALUES ($1) ON CONFLICT DO NOTHING",
                version,
            )
        print(f"  ✓ Applied: {version}")
    except Exception as e:
        print(f"  ✗ Failed: {version}")
        print(f"    Error: {e}")
        raise


async def cmd_up() -> None:
    """Run all pending migrations."""
    conn = await get_connection()
    try:
        await ensure_migrations_table(conn)

        migration_files = get_migration_files()
        applied = await get_applied_migrations(conn)

        pending = [f for f in migration_files if f.stem not in applied]

        if not pending:
            print("No pending migrations.")
            return

        print(f"Found {len(pending)} pending migration(s):\n")

        for migration_file in pending:
            await run_migration(conn, migration_file)

        print("\n✓ All migrations applied successfully.")
    finally:
        await conn.close()


async def cmd_status() -> None:
    """Show migration status."""
    conn = await get_connection()
    try:
        await ensure_migrations_table(conn)

        migration_files = get_migration_files()
        applied = await get_applied_migrations(conn)

        print("Migration Status:\n")
        print(f"{'Version':<40} {'Status':<10}")
        print("-" * 50)

        for migration_file in migration_files:
            version = migration_file.stem
            status = "applied" if version in applied else "pending"
            print(f"{version:<40} {status:<10}")

        applied_count = len([f for f in migration_files if f.stem in applied])
        pending_count = len(migration_files) - applied_count

        print("-" * 50)
        print(
            f"Total: {len(migration_files)} migrations "
            f"({applied_count} applied, {pending_count} pending)"
        )
    finally:
        await conn.close()


async def cmd_reset() -> None:
    """Clear the migrations table."""
    conn = await get_connection()
    try:
        print("WARNING: This will clear the migrations tracking table.")
        print("This does NOT undo the actual schema changes.")
        confirm = input("Continue? [y/N]: ")
        if confirm.lower() != "y":
            print("Aborted.")
            return

        await conn.execute(f"DROP TABLE IF EXISTS {MIGRATIONS_TABLE}")
        print(f"✓ Dropped {MIGRATIONS_TABLE} table.")
    finally:
        await conn.close()


def main() -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Database migration tool for Supabase")
    parser.add_argument(
        "command",
        choices=["up", "status", "reset"],
        help="Migration command to run",
    )

    args = parser.parse_args()

    if args.command == "up":
        asyncio.run(cmd_up())
    elif args.command == "status":
        asyncio.run(cmd_status())
    elif args.command == "reset":
        asyncio.run(cmd_reset())


if __name__ == "__main__":
    main()
