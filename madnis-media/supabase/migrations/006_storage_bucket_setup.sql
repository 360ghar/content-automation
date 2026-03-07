-- Migration: 006_storage_bucket_setup
-- Description: Create storage bucket for assets and configure policies
-- Fixes: "Bucket not found" and RLS policy errors during pipeline asset generation

-- ============================================================================
-- STORAGE BUCKET CREATION
-- ============================================================================

-- Create the assets storage bucket if it doesn't exist
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'assets',
    'assets',
    true,  -- Public bucket so generated assets are accessible
    52428800,  -- 50MB limit
    ARRAY['image/png', 'image/jpeg', 'image/jpg', 'image/gif', 'image/webp', 'video/mp4', 'video/webm', 'audio/mpeg', 'audio/wav']
)
ON CONFLICT (id) DO NOTHING;

-- ============================================================================
-- STORAGE POLICIES
-- ============================================================================

-- Allow public read access to assets (they're generated content for videos)
DROP POLICY IF EXISTS "Public read access for assets bucket" ON storage.objects;
CREATE POLICY "Public read access for assets bucket"
    ON storage.objects FOR SELECT
    USING (bucket_id = 'assets');

-- Allow authenticated users to upload only inside projects they own.
-- Expected object key format: <project_id>/<asset_type>/<filename>
DROP POLICY IF EXISTS "Users can upload to own project folders" ON storage.objects;
CREATE POLICY "Users can upload to own project folders"
    ON storage.objects FOR INSERT
    WITH CHECK (
        bucket_id = 'assets'
        AND auth.role() = 'authenticated'
        AND EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id::text = split_part(storage.objects.name, '/', 1)
            AND projects.user_id = auth.uid()
        )
    );

-- Allow service role full access (bypasses RLS, but explicit policy for clarity)
-- Note: Service role already bypasses RLS, but this documents the intent
-- CREATE POLICY "Service role full access to assets"
--     ON storage.objects FOR ALL
--     USING (auth.jwt() ->> 'role' = 'service_role');

-- Allow users to update their own uploads
DROP POLICY IF EXISTS "Users can update own uploads" ON storage.objects;
CREATE POLICY "Users can update own uploads"
    ON storage.objects FOR UPDATE
    USING (
        bucket_id = 'assets'
        AND auth.role() = 'authenticated'
        AND EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id::text = split_part(storage.objects.name, '/', 1)
            AND projects.user_id = auth.uid()
        )
    )
    WITH CHECK (
        bucket_id = 'assets'
        AND auth.role() = 'authenticated'
        AND EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id::text = split_part(storage.objects.name, '/', 1)
            AND projects.user_id = auth.uid()
        )
    );

-- Allow users to delete their own uploads
DROP POLICY IF EXISTS "Users can delete own uploads" ON storage.objects;
CREATE POLICY "Users can delete own uploads"
    ON storage.objects FOR DELETE
    USING (
        bucket_id = 'assets'
        AND auth.role() = 'authenticated'
        AND EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id::text = split_part(storage.objects.name, '/', 1)
            AND projects.user_id = auth.uid()
        )
    );

-- ============================================================================
-- ASSETS TABLE RLS POLICY UPDATE
-- ============================================================================

-- Remove permissive policy and scope asset table management to service role only.
DROP POLICY IF EXISTS "Service role can manage all assets" ON assets;
CREATE POLICY "Service role can manage all assets"
    ON assets FOR ALL
    USING ((auth.jwt() ->> 'role') = 'service_role')
    WITH CHECK ((auth.jwt() ->> 'role') = 'service_role');

-- Note: The above policy is permissive because:
-- 1. The service role already bypasses RLS by default
-- 2. The backend enforces project ownership at the API layer
-- 3. Pipeline operations run in background without user context
