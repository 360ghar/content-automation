-- Migration 008: Enum fixes and missing constraints
-- Fixes: message_role missing 'ai', export_status missing 'complete',
--         invoice amount constraint, export progress constraint

-- 1. Add 'ai' value to message_role enum for backward compatibility
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_enum WHERE enumlabel = 'ai' AND enumtypid = 'message_role'::regtype) THEN
        ALTER TYPE message_role ADD VALUE 'ai';
    END IF;
END $$;

-- 2. Add 'complete' to export_status enum for consistency with generation_status
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_enum WHERE enumlabel = 'complete' AND enumtypid = 'export_status'::regtype) THEN
        ALTER TYPE export_status ADD VALUE 'complete';
    END IF;
END $$;

-- 3. Add CHECK constraint on invoices.amount (non-negative)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.check_constraints
        WHERE constraint_name = 'chk_invoices_amount'
    ) THEN
        ALTER TABLE invoices
            ADD CONSTRAINT chk_invoices_amount CHECK (amount >= 0);
    END IF;
END $$;

-- 4. Add CHECK constraint on exports.progress (0-100 range)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.check_constraints
        WHERE constraint_name = 'chk_exports_progress'
    ) THEN
        ALTER TABLE exports
            ADD CONSTRAINT chk_exports_progress CHECK (progress >= 0 AND progress <= 100);
    END IF;
END $$;

-- 5. Relax pipeline_audit_log phase upper bound (was hardcoded to 7)
DO $$
BEGIN
    -- Drop old constraint if it exists and recreate with just >= 0
    IF EXISTS (
        SELECT 1 FROM information_schema.check_constraints
        WHERE constraint_name = 'chk_pipeline_audit_log_phase'
    ) THEN
        ALTER TABLE pipeline_audit_log DROP CONSTRAINT chk_pipeline_audit_log_phase;
        ALTER TABLE pipeline_audit_log
            ADD CONSTRAINT chk_pipeline_audit_log_phase CHECK (phase >= 0);
    END IF;
END $$;
