# Madnis Media — Code Review Index

_Branch: `claude/codebase-review-aba2u`_
_Review type: comprehensive end-to-end audit (bottom-up: DB → backend → frontend)_

**Path convention:** every file reference in this directory uses repo-root-relative paths. Backend code lives under `madnis-media/apps/backend/...`, frontend code under `madnis-media/apps/frontend/...`, and migrations under `madnis-media/supabase/migrations/...`.

## Status

| Wave | Scope | Status | Output |
|---|---|---|---|
| W0 | Repo topology & conventions | Completed | [wave-0-cheat-sheet.md](./wave-0-cheat-sheet.md) |
| W1 | Data layer (schema, repos, pipeline primitives) | Completed (direct audit after sub-agent timeouts/rate-limit) | [wave-1-critical-findings.md](./wave-1-critical-findings.md) |
| W2 | Backend services & pipeline | Pending — blocked on sub-agent usage limit | See [remaining-waves-plan.md](./remaining-waves-plan.md) |
| W3 | Backend API routes | Pending — blocked | See [remaining-waves-plan.md](./remaining-waves-plan.md) |
| W4 | Frontend stores/services/pages | Pending — blocked | See [remaining-waves-plan.md](./remaining-waves-plan.md) |
| W5 | Cross-cutting audits | Pending — blocked | See [remaining-waves-plan.md](./remaining-waves-plan.md) |
| W6 | Contract-sync cross-checks | Pending — blocked | See [remaining-waves-plan.md](./remaining-waves-plan.md) |
| W7 | Unified consolidated report | Pending — blocked | See [remaining-waves-plan.md](./remaining-waves-plan.md) |

## Verified critical findings (from Wave 1)

From Wave 1 — see [wave-1-critical-findings.md](./wave-1-critical-findings.md) for full analysis with reproductions and fix directions.

**P0 (critical):**

1. Distributed lock heartbeat silent takeover → concurrent pipeline execution — `madnis-media/apps/backend/app/pipeline/distributed_lock.py:70-77`
2. FK `shots.location_id → locations(location_id)` references non-unique column — `madnis-media/supabase/migrations/007_schema_hardening.sql:14-18`
3. Silent `admin_client` fallback on user-scoped client failure → privilege elevation — `madnis-media/apps/backend/app/db/repository.py:100-108`
4. `batch_update_status` non-atomic partial failure — `madnis-media/apps/backend/app/db/repository.py:979-1003`

**P1 (important):**

5. `service_role` FOR ALL bypasses append-only DENY policies — `madnis-media/supabase/migrations/005_security_policies.sql:593-603`
6. `ProjectRepository.update_project(metadata=...)` overwrites `master_script` column — `madnis-media/apps/backend/app/db/repository.py:489-518`
7. Default `VITE_WS_URL` fallback points to wrong port — `madnis-media/apps/frontend/src/services/websocketService.ts:62`
8. `snakeToCamel` helper defined but not auto-applied — `madnis-media/apps/frontend/src/services/api.ts:78-91`
9. Hard `window.location.href` redirect on 401 loses state — `madnis-media/apps/frontend/src/services/api.ts:295-316`
10. Lock conflict detection via error-message substring match — `madnis-media/apps/backend/app/pipeline/distributed_lock.py:52-59`
11. Blanket `GRANT ALL ON ALL TABLES` to `authenticated` — `madnis-media/supabase/migrations/005_security_policies.sql:27-28`

**P2 (quality):**

12. Lenient email regex — `madnis-media/supabase/migrations/001_core_schema.sql:132`
13. `ALTER TYPE ADD VALUE` transaction fragility — `madnis-media/supabase/migrations/008_enum_and_constraint_fixes.sql:6-19`
14. JSONB columns without CHECK constraints — `madnis-media/supabase/migrations/001_core_schema.sql:149-167, 274-285`
15. `ilike` with manual escape + full-scan pattern — `madnis-media/apps/backend/app/db/repository.py:404-407, 446-449`

## To resume the review

Open [remaining-waves-plan.md](./remaining-waves-plan.md) for the full Wave 2–7 execution plan (scope, ownership map, execution order, verification criteria). That file is the authoritative, in-repo reference — there are no external paths.
