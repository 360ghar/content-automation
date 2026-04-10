-- Madnis Media - Complete Database Reset
-- File: manual/reset_database.sql
--
-- WARNING: This script completely resets the database.
-- Use only for development/testing. NEVER run in production.
--
-- Usage:
--   1. In Supabase SQL Editor, run this script first
--   2. Then run migrations in order:001_core_schema.sql through 006_storage_setup.sql
--   3. Finally run seeds: seeds/001_subscription_plans.sql

-- ============================================================================
-- SCHEMA RESET
-- ============================================================================

DROP SCHEMA IF EXISTS public CASCADE;
CREATE SCHEMA public;

-- Recreate extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Grant permissions
GRANT ALL ON SCHEMA public TO PUBLIC;
GRANT ALL ON SCHEMA public TO anon;
GRANT ALL ON SCHEMA public TO authenticated;
GRANT ALL ON SCHEMA public TO service_role;

-- ============================================================================
-- POST-RESET NOTES
-- ============================================================================
--
-- After running this reset, apply migrations in order:
--   001_core_schema.sql
--   002_billing_schema.sql
--   003_media_schema.sql
--   004_audit_schema.sql
--   005_security_policies.sql
--   006_storage_setup.sql
--
-- Then apply seed data:
--   seeds/001_subscription_plans.sql
--
-- Note: Supabase auth schema is not affected by this reset.
-- Users and auth.users table remain intact.