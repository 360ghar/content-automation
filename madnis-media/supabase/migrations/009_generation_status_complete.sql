-- Migration 009: Add 'complete' to generation_status enum for backward compatibility
-- This ensures that any code using 'complete' will work correctly with the database

-- Add 'complete' to generation_status enum if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_enum 
        WHERE enumlabel = 'complete' 
        AND enumtypid = 'generation_status'::regtype
    ) THEN
        ALTER TYPE generation_status ADD VALUE 'complete';
    END IF;
END $$;

-- Add comment clarifying that both 'complete' and 'completed' are valid
COMMENT ON TYPE generation_status IS 'Asset/shot generation status. Both ''complete'' and ''completed'' are valid and treated equivalently.';
