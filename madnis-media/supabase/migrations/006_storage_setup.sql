-- Madnis Media Video Generation Platform - Storage Setup
-- Migration: 006_storage_setup.sql
--
-- This migration sets up storage bucket and policies:
--   - Creates 'assets' storage bucket
--   - Configures storage policies for authenticated users
--   - Bucket is private (not public) for security
--
-- Note: Storage policies use project ownership verification
-- Object key format: <project_id>/<asset_type>/<filename>

-- ============================================================================
-- STORAGE BUCKET CREATION
-- ============================================================================

INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'assets',
    'assets',
    false,-- Private bucket for security
    52428800,  --50MB limit
    ARRAY['image/png', 'image/jpeg', 'image/jpg', 'image/gif', 'image/webp', 'video/mp4', 'video/webm', 'audio/mpeg', 'audio/wav']
)
ON CONFLICT (id) DO NOTHING;

-- ============================================================================
-- STORAGE OBJECT POLICIES
-- ============================================================================

-- Allow authenticated users to read files in their own project folders
CREATE POLICY "storage_objects_select_own"
    ON storage.objects FOR SELECT
    USING (
        bucket_id = 'assets'
        AND auth.role() = 'authenticated'
        AND EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id::text = split_part(storage.objects.name, '/', 1)
            AND projects.user_id = auth.uid()
        )
    );

-- Allow authenticated users to upload to their own project folders
CREATE POLICY "storage_objects_insert_own"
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

-- Allow authenticated users to update files in their own project folders
CREATE POLICY "storage_objects_update_own"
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

-- Allow authenticated users to delete files in their own project folders
CREATE POLICY "storage_objects_delete_own"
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
