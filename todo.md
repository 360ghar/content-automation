# Madnis Media — Comprehensive Implementation Todo

_Last updated: 2026-02-27_

## P0 — Critical Architecture / Data-Flow Issues

- [x] Replace in-memory backend stores with persistent repositories across routes:
  - `apps/backend/app/api/routes/projects.py` (`_projects_db`)
  - `apps/backend/app/api/routes/pipeline.py` (`_pipeline_states`)
  - `apps/backend/app/api/routes/chat.py` (`_conversations_db`)
  - `apps/backend/app/api/routes/assets.py` (`_assets_db`)
  - `apps/backend/app/api/routes/shots.py` (`_shots_db`)
  - `apps/backend/app/api/routes/export.py` (`_exports_db`)
  - `apps/backend/app/api/routes/auth.py` (`_users_db`)
- [x] Wire API pipeline endpoints to real orchestrator (`app/pipeline/orchestrator.py`) instead of simulated pipeline state transitions in `app/api/routes/pipeline.py`.
- [x] Resolve DB schema/repository mismatches (currently blocking real persistence):
  - `projects` migration uses `user_id`, `title`; backend expects `owner_id`, `name`.
  - migration table `chat_messages`; repository expects `conversation_messages`.
  - route/repo naming consistency for related entities (shots/assets/activity/conversations).
- [x] Unify source-of-truth for auth and user profiles (in-memory auth route vs Supabase-backed repos).
- [x] Implement PRD Production Bundle durability semantics at phase checkpoints (persist resumable bundle snapshots, not only route-level status JSON).
  - Evidence: current persistence centers on `pipeline_status` updates in `apps/backend/app/pipeline/orchestrator.py`; no explicit bundle snapshot persistence workflow.

## P0 — Placeholders / Mock Outputs in Backend

- [x] Replace placeholder video clip URLs in `apps/backend/app/pipeline/phases.py`:
  - `placeholder://video_*.mp4`
- [x] Replace placeholder dialogue/music/SFX URLs in `apps/backend/app/pipeline/phases.py`:
  - `placeholder://dialogue_*.mp3`
  - `placeholder://background_music.mp3`
  - `placeholder://sfx_*.mp3`
- [x] Replace placeholder assembly/export URLs and timestamp in `apps/backend/app/pipeline/phases.py`:
  - `placeholder://assembled_video.mp4`
  - `placeholder://color_graded_video.mp4`
  - `placeholder://final_export.mp4`
  - `created_at: "placeholder_timestamp"`
- [x] Replace mock binary responses:
  - `apps/backend/app/api/routes/export.py` -> `yield b"Mock video file content"`
  - `apps/backend/app/api/routes/assets.py` -> `yield b"Mock file content"`
- [x] Implement real usage aggregation in `apps/backend/app/api/routes/billing.py` (currently returns hardcoded 0 values).

## P0 — Security / Access Control Gaps

- [x] Add missing project access check in `apps/backend/app/api/routes/generation.py` (explicit TODO present).
- [x] Complete `get_current_user_id` in `apps/backend/app/db/supabase.py` (currently `NotImplementedError`).
- [x] Review token handling consistency between HTTP and WS paths and enforce a single auth strategy.

## P1 — Pipeline Feature Gaps vs PRD

- [x] Implement PRD-compliant Phase 5 Veo integration (image-to-video via provider-specific contract, retry/fallback semantics, and QC-driven re-prompt loop).
- [x] Implement PRD-compliant Phase 6 audio integrations:
  - dialogue TTS
  - background music generation
  - SFX generation
- [x] Implement PRD-compliant Phase 7 deterministic FFmpeg assembly/export pipeline:
  - transition rendering
  - audio mixing + ducking
  - color grading/LUT application
  - deterministic export profiles
  - Evidence: current media flow delegates to generic external endpoints in `apps/backend/app/services/media_pipeline_service.py`; no local FFmpeg filtergraph orchestration.
- [x] Implement phase-level checkpoint persistence and resume semantics in DB (Production Bundle behavior from PRD).
  - Implemented baseline: `pipeline_status` now persists `phase_timestamps`, `retry_history`, checkpoint state, and resume metadata.
- [x] Implement real QC retry loops with enforced score thresholds and phase-level decisioning (asset/frame/clip acceptance gates).
  - Evidence: `qc_agent` is initialized in multiple phases but not used for hard pass/fail gating in `apps/backend/app/pipeline/phases.py`.
- [x] Implement cost and ETA telemetry from real operations.
  - Implemented baseline: cost/time estimate websocket events and persistence are in place.

## P1 — Backend Quality / Logic Issues

- [x] Fix `PhaseResult.phase` fallback type bug in `app/pipeline/orchestrator.py` (`handler.__class__.__name__` passed where enum is expected).
- [x] Persist and expose meaningful `phase_progress`/`overall_progress` values from real execution rather than static increments.
- [x] Ensure route status values and model enums are consistently mapped (`complete` vs `completed`, etc.).
- [x] Remove unused imports / dead code (e.g., unused `Depends`, `PermissionDeniedError` in generation routes).

## P1 — WebSocket / Realtime Gaps

- [x] Integrate websocket event emitters from `apps/backend/app/utils/websocket.py` into real pipeline execution.
- [x] Emit PRD/dashboard-relevant events (`phase_changed`, `asset_generated`, `shot_video_complete`, `cost_updated`, `time_estimate`) from actual jobs.
- [x] Add frontend subscriptions and store updates for realtime events (`websocketService` is present but not integrated).
- [x] Emit and consume full PRD dashboard event coverage (notably QC result and shot failure events) across backend orchestrator and frontend dashboard.
  - Evidence: constants like `ASSET_QC_RESULT` and `SHOT_FAILED` exist in `apps/backend/app/utils/websocket.py` but are not emitted from orchestrator execution paths.

## P1 — Frontend Mock/Placeholder Implementations

- [x] Replace dashboard storage/cost mock values in `apps/frontend/src/pages/DashboardPage.tsx` (`mockStorage`).
- [x] Replace fully mock `PipelineDashboardPage.tsx`:
  - `generateMockShots`
  - `generateMockAssets`
  - `generateMockAudioTracks`
  - `generateMockActivities`
  - `generateMockPrompts`
  - `picsum.photos` thumbnails
  - local timer-based fake progress
- [x] Replace stubbed action handlers using `console.log` in:
  - `pages/ProjectPage.tsx`
  - `pages/PipelineDashboardPage.tsx`
  - `components/chat/ChatMessage.tsx`
- [x] Replace static API key/rate-limit placeholders in `pages/SettingsPage.tsx`.
- [x] Wire up `pages/HelpPage.tsx` contact form (currently UI-only).
- [x] Decide and implement voice input path or hide “coming soon” microphone affordance in `components/chat/ChatInput.tsx`.
- [x] Complete PRD Professional Pipeline Dashboard editing loop:
  - persist prompt edits via backend APIs (not only UI callbacks)
  - wire per-prompt regenerate/update endpoints (`/projects/{id}/prompts/{promptId}` style contract)
  - ensure manual asset replacement flow is project-scoped and reflected in prompt/shot state
  - Evidence: no backend prompt-edit route currently; frontend prompt edit path is not fully persisted end-to-end.

## P1 — Export & Delivery Parity Gaps

- [x] Align export behaviors with PRD export profile semantics (Web/Social, Platform Streaming, Editorial Master, Short-form Vertical) and deterministic assembly options.
  - Evidence: `apps/backend/app/api/routes/export.py` currently exposes basic format/resolution fields but not full profile-level behavior.

## P1 — Frontend API Contract Inconsistencies / Bugs

- [x] Fix `authService.ts` endpoint mismatches with backend:
  - uses `/auth/profile` but backend exposes `/auth/me`
  - uses `/auth/update-password` but backend does not expose it
  - reset flow expects `/auth/reset-password` payload incompatible with current forgot/reset flow usage
- [x] Fix `ResetPasswordPage.tsx` calling `updateProfile({ password })` instead of proper reset-password endpoint.
- [x] Normalize inconsistent response-shape assumptions between services/stores (`{data: ...}` vs direct payload objects).
- [x] Consolidate repeated API base/token extraction logic duplicated across services/stores.

## P1 — Checkpoint UX Integration Gaps

- [x] Integrate checkpoint modals (`BriefReviewModal`, `AssetGalleryModal`, `ScriptReviewModal`) into active project/pipeline flow.
- [x] Bind checkpoint decisions to live pipeline status and route actions.
- [x] Show accurate checkpoint state in chat/context sidebar and pipeline dashboard.

## P1 — Shared Types / Semantics Issues

- [x] Clean up `packages/shared/src/types/index.ts` phase enum aliasing:
  - `EDITING = video_generation`
  - `QC = audio_production`
  - `EXPORT = assembly`
  This creates semantic ambiguity for UI/state logic.
- [x] Align frontend `types/models.ts` and backend enums/statuses to avoid dual mappings and drift.

## P2 — Operational / Reliability Improvements

- [x] Add robust error surfacing for async pipeline failures and retries in UI.
- [x] Add smoke tests for full API contract with persistent storage path (non in-memory).
- [x] Add regression tests for auth endpoints and reset-password flow consistency.
- [x] Add integration tests for checkpoint approval/regeneration transitions with real orchestrator.
- [x] Add staging verification suite for provider integrations required by PRD (Veo, TTS, music, SFX) including fallback and retry behavior.
- [x] Add restart/recovery verification for checkpoint/resume durability under failure/redeploy scenarios.
- [x] Add realtime contract verification tests for dashboard event lifecycle (`phase_changed`, `asset_generated`, `asset_qc_result`, `shot_video_complete`, `shot_failed`, `cost_updated`, `time_estimate`).

## P2 — Data Model Consistency Tasks

- [x] Reconcile `message_role` enum mismatch (`ai` in DB enum vs `assistant` in app usage).
- [x] Verify migration fields and repository filters/indexes align for all billing tables and joins.
- [x] Standardize naming for timestamps and status fields across all API responses.

## Validation Gate (for implementation phases)

- [x] Backend: `ruff check .`
- [x] Backend: `pytest`
- [x] Frontend: `npm run lint`
- [x] Frontend: `npm run test`
- [x] Frontend: `npm run build` (run only at milestone/pre-merge, not every small iteration)
