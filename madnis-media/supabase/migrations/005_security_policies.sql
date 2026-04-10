-- Madnis Media Video Generation Platform - Security Policies
-- Migration: 005_security_policies.sql
--
-- This migration creates all Row Level Security policies and grants:
--   - RLS policies for all tables (consolidated)
--   - Explicit GRANT/REVOKE for anon, authenticated, service_role
--   - Function execution grants
--
-- Best Practices Applied:
--   - All policies defined once (no duplicate definitions)
--   - Clear naming convention for policies
--   - service_role has full access for backend operations
--   - authenticated users have project-scoped access
--   - anon has minimal read-only access

-- ============================================================================
-- SCHEMA GRANTS
-- ============================================================================

GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;

-- ============================================================================
-- TABLE GRANTS
-- ============================================================================

-- Core tables
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO service_role;
GRANT SELECT ON TABLE subscription_plans TO anon;

-- Sequence grants for auto-increment
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO authenticated, service_role;

-- ============================================================================
-- DEFAULT PRIVILEGES
-- ============================================================================

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO authenticated;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO service_role;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO authenticated, service_role;

-- ============================================================================
-- ROUTINE GRANTS
-- ============================================================================

REVOKE EXECUTE ON ALL ROUTINES IN SCHEMA public FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON ALL ROUTINES IN SCHEMA public TO service_role;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    REVOKE EXECUTE ON ROUTINES FROM PUBLIC, anon, authenticated;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT EXECUTE ON ROUTINES TO service_role;

-- ============================================================================
-- USERS POLICIES
-- ============================================================================

CREATE POLICY "users_select_own" ON users
    FOR SELECT USING (auth.uid() = id);

CREATE POLICY "users_update_own" ON users
    FOR UPDATE USING (auth.uid() = id);

CREATE POLICY "users_insert_own" ON users
    FOR INSERT WITH CHECK (auth.uid() = id);

-- ============================================================================
-- PROJECTS POLICIES
-- ============================================================================

CREATE POLICY "projects_select_own" ON projects
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "projects_insert_own" ON projects
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "projects_update_own" ON projects
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "projects_delete_own" ON projects
    FOR DELETE USING (auth.uid() = user_id);

-- ============================================================================
-- CONVERSATION_MESSAGES POLICIES
-- ============================================================================

CREATE POLICY "conversation_messages_select_own" ON conversation_messages
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = conversation_messages.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "conversation_messages_insert_own" ON conversation_messages
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = conversation_messages.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- ============================================================================
-- CHARACTERS POLICIES
-- ============================================================================

CREATE POLICY "characters_select_own" ON characters
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = characters.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "characters_insert_own" ON characters
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = characters.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "characters_update_own" ON characters
    FOR UPDATE USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = characters.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "characters_delete_own" ON characters
    FOR DELETE USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = characters.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- ============================================================================
-- LOCATIONS POLICIES
-- ============================================================================

CREATE POLICY "locations_select_own" ON locations
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = locations.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "locations_insert_own" ON locations
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = locations.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "locations_update_own" ON locations
    FOR UPDATE USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = locations.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "locations_delete_own" ON locations
    FOR DELETE USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = locations.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- ============================================================================
-- PROPS POLICIES
-- ============================================================================

CREATE POLICY "props_select_own" ON props
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = props.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "props_insert_own" ON props
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = props.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "props_update_own" ON props
    FOR UPDATE USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = props.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "props_delete_own" ON props
    FOR DELETE USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = props.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- ============================================================================
-- SHOTS POLICIES
-- ============================================================================

CREATE POLICY "shots_select_own" ON shots
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = shots.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "shots_insert_own" ON shots
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = shots.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "shots_update_own" ON shots
    FOR UPDATE USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = shots.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "shots_delete_own" ON shots
    FOR DELETE USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = shots.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- ============================================================================
-- ASSETS POLICIES
-- ============================================================================

CREATE POLICY "assets_select_own" ON assets
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = assets.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "assets_insert_own" ON assets
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = assets.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "assets_update_own" ON assets
    FOR UPDATE USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = assets.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "assets_delete_own" ON assets
    FOR DELETE USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = assets.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "assets_service_role_all" ON assets
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- ============================================================================
-- PIPELINE_EVENTS POLICIES
-- ============================================================================

CREATE POLICY "pipeline_events_select_own" ON pipeline_events
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = pipeline_events.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "pipeline_events_insert_own" ON pipeline_events
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = pipeline_events.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- ============================================================================
-- ACTIVITY_LOG POLICIES
-- ============================================================================

CREATE POLICY "activity_log_select_own" ON activity_log
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = activity_log.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "activity_log_insert_own" ON activity_log
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = activity_log.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- ============================================================================
-- BILLING POLICIES
-- ============================================================================

-- Subscription plans are publicly readable (active only)
CREATE POLICY "subscription_plans_select_active" ON subscription_plans
    FOR SELECT USING (is_active = TRUE);

-- User subscriptions
CREATE POLICY "user_subscriptions_select_own" ON user_subscriptions
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "user_subscriptions_insert_own" ON user_subscriptions
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "user_subscriptions_update_own" ON user_subscriptions
    FOR UPDATE USING (auth.uid() = user_id);

-- Payment methods
CREATE POLICY "payment_methods_select_own" ON payment_methods
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "payment_methods_insert_own" ON payment_methods
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "payment_methods_update_own" ON payment_methods
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "payment_methods_delete_own" ON payment_methods
    FOR DELETE USING (auth.uid() = user_id);

-- Invoices
CREATE POLICY "invoices_select_own" ON invoices
    FOR SELECT USING (auth.uid() = user_id);

-- ============================================================================
-- MEDIA POLICIES (exports, pipeline_prompts, pipeline_locks)
-- ============================================================================

-- Exports
CREATE POLICY "exports_select_own" ON exports
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = exports.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "exports_insert_own" ON exports
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = exports.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "exports_update_own" ON exports
    FOR UPDATE USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = exports.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- Pipeline prompts
CREATE POLICY "pipeline_prompts_select_own" ON pipeline_prompts
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = pipeline_prompts.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "pipeline_prompts_insert_own" ON pipeline_prompts
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = pipeline_prompts.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "pipeline_prompts_service_role_all" ON pipeline_prompts
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- Pipeline locks (service role only)
CREATE POLICY "pipeline_locks_service_role_all" ON pipeline_locks
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- ============================================================================
-- AUDIT POLICIES (generation_attempts, reference_usages, etc.)
-- ============================================================================

-- Generation attempts
CREATE POLICY "generation_attempts_select_own" ON generation_attempts
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = generation_attempts.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "generation_attempts_insert_own" ON generation_attempts
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = generation_attempts.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- Reference usages
CREATE POLICY "reference_usages_select_own" ON reference_usages
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = reference_usages.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "reference_usages_insert_own" ON reference_usages
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = reference_usages.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- Pipeline audit log
CREATE POLICY "pipeline_audit_log_select_own" ON pipeline_audit_log
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = pipeline_audit_log.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "pipeline_audit_log_insert_own" ON pipeline_audit_log
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = pipeline_audit_log.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- Prompt versions
CREATE POLICY "prompt_versions_select_own" ON prompt_versions
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = prompt_versions.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "prompt_versions_insert_own" ON prompt_versions
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = prompt_versions.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- Asset relationships
CREATE POLICY "asset_relationships_select_own" ON asset_relationships
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = asset_relationships.project_id
            AND projects.user_id = auth.uid()
        )
    );

CREATE POLICY "asset_relationships_insert_own" ON asset_relationships
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = asset_relationships.project_id
            AND projects.user_id = auth.uid()
        )
    );

-- ============================================================================
-- SERVICE ROLE POLICIES FOR AUDIT TABLES
-- ============================================================================

CREATE POLICY "generation_attempts_service_role_all" ON generation_attempts
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

CREATE POLICY "reference_usages_service_role_all" ON reference_usages
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

CREATE POLICY "pipeline_audit_log_service_role_all" ON pipeline_audit_log
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

CREATE POLICY "prompt_versions_service_role_all" ON prompt_versions
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

CREATE POLICY "asset_relationships_service_role_all" ON asset_relationships
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

CREATE POLICY "pipeline_events_service_role_all" ON pipeline_events
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

CREATE POLICY "activity_log_service_role_all" ON activity_log
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);