-- Migration 007: Schema hardening
-- Fixes: missing FK constraints, missing RLS policies, missing UNIQUE constraints

-- ============================================================================
-- 1. Add missing foreign key constraint on shots.location_id
-- ============================================================================

-- Only add if constraint doesn't already exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_shots_location'
    ) THEN
        ALTER TABLE shots
            ADD CONSTRAINT fk_shots_location
            FOREIGN KEY (location_id) REFERENCES locations(location_id)
            ON DELETE SET NULL;
    END IF;
END $$;

-- ============================================================================
-- 2. Add missing RLS policies for UPDATE/DELETE on append-only tables
-- Explicitly deny UPDATE/DELETE on tables that should be append-only
-- ============================================================================

-- conversation_messages: deny UPDATE and DELETE (append-only chat log)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'conversation_messages' AND policyname = 'conversation_messages_deny_update'
    ) THEN
        CREATE POLICY "conversation_messages_deny_update" ON conversation_messages
            FOR UPDATE USING (false);
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'conversation_messages' AND policyname = 'conversation_messages_deny_delete'
    ) THEN
        CREATE POLICY "conversation_messages_deny_delete" ON conversation_messages
            FOR DELETE USING (false);
    END IF;
END $$;

-- pipeline_events: deny UPDATE and DELETE (append-only event log)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'pipeline_events' AND policyname = 'pipeline_events_deny_update'
    ) THEN
        CREATE POLICY "pipeline_events_deny_update" ON pipeline_events
            FOR UPDATE USING (false);
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'pipeline_events' AND policyname = 'pipeline_events_deny_delete'
    ) THEN
        CREATE POLICY "pipeline_events_deny_delete" ON pipeline_events
            FOR DELETE USING (false);
    END IF;
END $$;

-- activity_log: deny UPDATE and DELETE (append-only audit log)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'activity_log' AND policyname = 'activity_log_deny_update'
    ) THEN
        CREATE POLICY "activity_log_deny_update" ON activity_log
            FOR UPDATE USING (false);
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'activity_log' AND policyname = 'activity_log_deny_delete'
    ) THEN
        CREATE POLICY "activity_log_deny_delete" ON activity_log
            FOR DELETE USING (false);
    END IF;
END $$;

-- ============================================================================
-- 3. Add missing UNIQUE constraints on Stripe IDs
-- ============================================================================

-- user_subscriptions.stripe_subscription_id (WHERE NOT NULL)
CREATE UNIQUE INDEX IF NOT EXISTS uq_user_subs_stripe_sub_id
    ON user_subscriptions(stripe_subscription_id)
    WHERE stripe_subscription_id IS NOT NULL;

-- payment_methods.stripe_payment_method_id (WHERE NOT NULL)
CREATE UNIQUE INDEX IF NOT EXISTS uq_payment_methods_stripe_id
    ON payment_methods(stripe_payment_method_id)
    WHERE stripe_payment_method_id IS NOT NULL;

-- invoices.stripe_invoice_id (WHERE NOT NULL)
CREATE UNIQUE INDEX IF NOT EXISTS uq_invoices_stripe_invoice_id
    ON invoices(stripe_invoice_id)
    WHERE stripe_invoice_id IS NOT NULL;

-- invoices.stripe_charge_id (WHERE NOT NULL)
CREATE UNIQUE INDEX IF NOT EXISTS uq_invoices_stripe_charge_id
    ON invoices(stripe_charge_id)
    WHERE stripe_charge_id IS NOT NULL;

-- ============================================================================
-- 4. Add payment method validation constraints
--
-- Uses ADD CONSTRAINT ... NOT VALID so the constraint is created even when
-- existing rows violate it (e.g. legacy test data).  A subsequent
-- VALIDATE CONSTRAINT call checks only future writes and performs the
-- existing-row validation as a separate, non-blocking step.
-- ============================================================================

-- Step 4a: Clean up any existing rows that would violate the constraints
--          before validation so that VALIDATE CONSTRAINT succeeds.
UPDATE payment_methods
    SET last_four = NULL
    WHERE last_four IS NOT NULL
      AND NOT (length(last_four) = 4 AND last_four ~ '^\d{4}$');

UPDATE payment_methods
    SET expiry_month = NULL
    WHERE expiry_month IS NOT NULL
      AND NOT (expiry_month >= 1 AND expiry_month <= 12);

UPDATE payment_methods
    SET expiry_year = NULL
    WHERE expiry_year IS NOT NULL
      AND NOT (expiry_year >= 2020 AND expiry_year <= 2050);

-- Step 4b: Add constraints as NOT VALID (skips existing-row scan).
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_payment_methods_last_four'
    ) THEN
        ALTER TABLE payment_methods
            ADD CONSTRAINT chk_payment_methods_last_four
            CHECK (last_four IS NULL OR (length(last_four) = 4 AND last_four ~ '^\d{4}$'))
            NOT VALID;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_payment_methods_expiry_month'
    ) THEN
        ALTER TABLE payment_methods
            ADD CONSTRAINT chk_payment_methods_expiry_month
            CHECK (expiry_month IS NULL OR (expiry_month >= 1 AND expiry_month <= 12))
            NOT VALID;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_payment_methods_expiry_year'
    ) THEN
        ALTER TABLE payment_methods
            ADD CONSTRAINT chk_payment_methods_expiry_year
            CHECK (expiry_year IS NULL OR (expiry_year >= 2020 AND expiry_year <= 2050))
            NOT VALID;
    END IF;
END $$;

-- Step 4c: Validate the constraints (now that violating rows have been
--          cleaned up above this is guaranteed to succeed).
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'chk_payment_methods_last_four' AND NOT convalidated
    ) THEN
        ALTER TABLE payment_methods VALIDATE CONSTRAINT chk_payment_methods_last_four;
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'chk_payment_methods_expiry_month' AND NOT convalidated
    ) THEN
        ALTER TABLE payment_methods VALIDATE CONSTRAINT chk_payment_methods_expiry_month;
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'chk_payment_methods_expiry_year' AND NOT convalidated
    ) THEN
        ALTER TABLE payment_methods VALIDATE CONSTRAINT chk_payment_methods_expiry_year;
    END IF;
END $$;
