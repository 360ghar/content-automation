# Code Review — Remaining Waves Plan (W2–W7)

_Authoritative in-repo plan for completing the review._ Path convention: every file reference is repo-root-relative.

## Context

Wave 0 (topology cheat sheet) and Wave 1 (data-layer findings via direct audit) are already in this directory. The remaining waves require additional sub-agent capacity and were deferred while rate limits are in effect. This document preserves the full execution plan so anyone with a fresh clone can resume the review cleanly.

## Review strategy

**Direction:** bottom-up. Schema and repositories define truth; services and routes compose; frontend consumes. Horizontal concerns (auth, realtime, errors, enums, JSONB) become dedicated cross-cutting tasks after their owning layers are reviewed. Contract-sync checks run after both sides of a feature have been audited independently.

**Parallelism rule:** cap concurrent agents at 5 per wave to bound context. Every agent receives the Wave-0 cheat sheet plus the Wave-1 findings list. Waves 5/6/7 receive only summary sections from prior waves, never full reports.

**Ownership rule:** an agent may read any file for reference but produces findings only for files it owns. Cross-boundary items are logged as `Cross-Refs` and resolved in Wave 7.

## Wave 2 — Backend services & pipeline (5 parallel tasks)

**W2.T1 — Core services (non-pipeline)**

- Scope: `madnis-media/apps/backend/app/services/ai_provider_service.py`, `image_generation_service.py`, `ideation_chat_service.py`, `project_details_service.py`, `circuit_breaker.py`, `billing_service.py`
- Questions: external-API resilience (retry/backoff/timeouts), circuit-breaker state transitions, SSE lifecycle, billing idempotency, cost attribution correctness.

**W2.T2 — Pipeline orchestrator**

- Scope: `madnis-media/apps/backend/app/pipeline/orchestrator.py` (~3400 LOC)
- Deliverable: state-machine table (states × events → transitions) with gaps.
- Focus: pause/resume semantics, resume-event re-arming, cost-tracker reset on resume, checkpoint-rejection cleanup, reentrancy, cancellation races.

**W2.T3 — Pipeline phases & planner**

- Scope: `madnis-media/apps/backend/app/pipeline/phases.py`, `madnis-media/apps/backend/app/services/media_pipeline_planner.py`, `media_pipeline_service.py`, `madnis-media/apps/backend/app/pipeline/cost_tracker.py`, `readiness.py`, `script_normalization.py`
- Deliverable: per-phase mini-reports (Phase 0 → Phase 7), planner review, readiness-gate correctness.

**W2.T4 — Export service**

- Scope: `madnis-media/apps/backend/app/services/project_export_service.py`, `export_snapshot.py`
- Focus: snapshot atomicity, large-file streaming, temp-file cleanup, download-URL expiry, race with concurrent edits.

**W2.T5 — Auth & access layer (backend)**

- Scope: `madnis-media/apps/backend/app/api/routes/auth.py`, `madnis-media/apps/backend/app/api/routes/access.py`, `madnis-media/apps/backend/app/api/deps.py`, `madnis-media/apps/backend/app/core/*`
- Deliverable: auth surface matrix (route → auth check → ownership check). All other route tasks defer auth findings here.

## Wave 3 — Backend API routes (4 parallel tasks)

**W3.T1 — Project, pipeline, generation routes**

- Scope: `madnis-media/apps/backend/app/api/routes/projects.py`, `pipeline.py` (1591 LOC), `generation.py`
- Focus: Pydantic validation, envelope consistency, checkpoint action routing, prompt CRUD authorization.

**W3.T2 — Chat, assets, shots routes**

- Scope: `madnis-media/apps/backend/app/api/routes/chat.py`, `assets.py`, `shots.py`
- Focus: SSE framing, asset upload validation, `asset_type` vs `type` naming drift, regenerate idempotency.

**W3.T3 — Billing & export routes**

- Scope: `madnis-media/apps/backend/app/api/routes/billing.py`, `export.py`
- Focus: webhook (if any), plan-enum sync, invoice pagination, download authorization, long-running status reporting.

**W3.T4 — WebSocket route**

- Scope: `madnis-media/apps/backend/app/api/routes/ws.py`
- Focus: dual-auth (URL param + first message), `last_event_id` replay, back-pressure, fire-and-forget implications.

## Wave 4 — Frontend (5 parallel tasks)

**W4.T1 — Auth, routing, layout**

- Scope: `madnis-media/apps/frontend/src/pages/auth/*`, `madnis-media/apps/frontend/src/auth/*`, `src/stores/authStore.ts`, `src/services/authService.ts`, `src/services/api.ts`, app router entrypoint, `src/components/layout/*`
- Focus: token storage, refresh interceptor, protected routes, redirect loops, base API client envelope handling.

**W4.T2 — Pipeline & project workspace**

- Scope: `madnis-media/apps/frontend/src/stores/pipelineStore.ts` (587 LOC), `pipelineChatStore.ts`, `src/services/pipelineService.ts` (420 LOC), `src/features/pipeline/*` (realtime reducer, `useProjectDetails`), `src/pages/ProjectWorkspace.tsx` (453 LOC), `src/features/workspace/*`, `src/components/pipeline`, `src/components/checkpoints`, `src/components/project`
- Deliverable: store state model + reducer transition audit vs backend events.

**W4.T3 — Chat, assets, shots, generation UI**

- Scope: `madnis-media/apps/frontend/src/stores/chatStore.ts`, `src/services/chatService.ts`, `src/services/assetService.ts`, `src/services/shotService.ts`, `src/pages/AIStudioPage.tsx`, `src/components/chat`, `src/components/assets`, related sections of `ProjectWorkspace.tsx`
- Focus: SSE consumption, asset-type field handling, optimistic updates, regenerate UX.

**W4.T4 — Billing, settings, profile, misc pages**

- Scope: `madnis-media/apps/frontend/src/stores/billingStore.ts`, `src/services/billingService.ts`, `src/pages/SettingsPage.tsx` (682 LOC), `ProfilePage.tsx`, `DashboardPage.tsx`, `LandingPage.tsx`, `VideosPage.tsx`, `TemplatesPage.tsx`, `HelpPage.tsx`, `SearchPage.tsx`, `src/stores/projectStore.ts`, `src/services/projectService.ts`, `projectDetailsService.ts`, `src/stores/themeStore.ts`, `uiStore.ts`, `src/components/dashboard`, `src/components/landing`, `src/components/theme`, `src/components/sidebar`, `src/components/ui`
- Focus: form validation, plan-enum drift, dead code, prop-drilling vs store usage.

**W4.T5 — WebSocket client & realtime integration**

- Scope: `madnis-media/apps/frontend/src/services/websocketService.ts` (352 LOC), all `useWebSocket` use-sites, reducer plumbing in `src/features/pipeline/`
- Deliverable: WS client state machine, reconnection/dedup audit, teardown-on-unmount check.

## Wave 5 — Cross-cutting audits (4 parallel tasks)

**W5.T1 — JSONB validation & shared types**

- Scope: `madnis-media/packages/shared/*`, all JSONB read/write sites (`user_preferences`, `creative_brief`, `master_script`, `pipeline_status`, asset metadata, qc_history)
- Deliverable: JSONB matrix (field → TS type → Python model → validator → writers).

**W5.T2 — Status / enum normalization**

- Scope: asset/shot/export status helpers across backend + frontend
- Deliverable: unified enum table (DB → repo → service → route → FE), duplication hot-spots.

**W5.T3 — Realtime event contract**

- Scope: WS producers (orchestrator, phases, services) + consumers (FE reducer, store actions) + replay path
- Deliverable: event catalogue (name → schema → producer(s) → consumer(s)), ack/ordering/replay gaps.

**W5.T4 — Error handling & observability**

- Scope: `madnis-media/apps/backend/app/core/exceptions.py`, global FastAPI handlers, route error responses, frontend error surfaces (`ErrorBoundary`, toast usage), logging/telemetry
- Deliverable: error-flow audit, PII leakage check, silent-catch list.

## Wave 6 — Contract-sync cross-checks (3 parallel tasks)

Each verifies URL paths, HTTP methods, request/response shapes, envelope shapes, and enum values between backend and frontend for its slice. Intentionally narrow and fast.

- **W6.T1 — Auth & projects sync** — W2.T5 + W3.T1 (projects) vs W4.T1 + W4.T4 (project pieces)
- **W6.T2 — Pipeline, generation, WS sync** — W3.T1 (pipeline/generation) + W3.T4 vs W4.T2 + W4.T5
- **W6.T3 — Chat, assets, shots, billing, export sync** — W3.T2 + W3.T3 vs W4.T3 + W4.T4 (billing/export)

Deliverable: per-endpoint diff table listing any mismatch (path, method, field name/shape, enum value, envelope wrapper).

## Wave 7 — Consolidation (1 task)

**W7.T1 — Unified critical-issues report**

- Input: all prior wave reports
- Output: deduplicated master report organized by severity (P0 data-loss/security, P1 correctness/UX breakage, P2 quality/tech-debt), each item with file:line, impact, confidence, suggested fix direction. Includes:
  - Index by subsystem
  - Traceability check: each known concern must appear with status `confirmed` / `not-found` / `needs-more-info`
  - Top-10 highest-priority items

## Standard report format (every sub-agent)

1. **Scope Audited** — exact file list + LOC; files deliberately skipped and why.
2. **Summary** — 3–5 sentence overview.
3. **Findings by Severity** — P0 / P1 / P2; each item: title, file:line, description, impact, confidence.
4. **Bugs** — concrete defects with reproduction notes.
5. **Missing Validation** — inputs/outputs lacking checks (schema, auth, bounds, types).
6. **Contract Mismatches** — anything deferred to Wave 6.
7. **Risky Patterns** — code smells, unsafe concurrency, hidden coupling.
8. **Recommended Fixes** — directional (no code), ordered by severity.
9. **Cross-Refs** — items touching files owned by other tasks (with owner tag).
10. **Open Questions** — anything requiring human judgment.

Wave 7 consumes sections 3, 6, 9 primarily; section 4 for reproductions.

## Execution order

1. Run **Wave 2** as 5 parallel Explore agents (cap at 5 concurrent).
2. Run **Wave 3** as 4 parallel Explore agents.
3. Run **Wave 4** as 5 parallel Explore agents (cap at 5 concurrent).
4. Feed Wave 1–4 summary sections into **Wave 5** (4 parallel Explore agents).
5. Feed relevant slices into **Wave 6** (3 parallel Explore agents).
6. Run **Wave 7** consolidation (1 agent with access to all prior summaries).
7. Write the consolidated Wave 7 report to `docs/code-review/wave-7-consolidated.md`.

All sub-agents are Explore-type (read-only). No file edits, no commits, no external calls beyond reads.

## Verification (how we know the review is complete)

- Every file listed in the ownership map has been opened by its primary owner.
- Every Wave 1 concern has a traceability status in the Wave 7 report.
- Every backend endpoint has an entry in a W3 report AND a matching entry in a W4 report AND a W6 cross-check row.
- Every pipeline phase (0–7) has a dedicated mini-report in W2.T3.
- Every Zustand store and frontend service file has an entry in one W4 task.
- Every WebSocket event has an entry in the W5.T3 catalogue with producer + consumer columns.
- The Wave 7 consolidated report contains: severity-sorted issue list, subsystem index, traceability table, top-10 priorities, and a list of items surfaced but dropped as non-issues with rationale.
