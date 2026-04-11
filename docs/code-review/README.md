# Madnis Media — Code Review Index

_Branch: `claude/codebase-review-aba2u`_
_Review type: comprehensive end-to-end audit (bottom-up: DB → backend → frontend)_

## Status

| Wave | Scope | Status | Output |
|---|---|---|---|
| W0 | Repo topology & conventions | ✅ Completed | [wave-0-cheat-sheet.md](./wave-0-cheat-sheet.md) |
| W1 | Data layer (schema, repos, pipeline primitives) | ✅ Completed (direct audit after sub-agent timeouts/rate-limit) | [wave-1-critical-findings.md](./wave-1-critical-findings.md) |
| W2 | Backend services & pipeline | ❌ Blocked on sub-agent usage limit (resets 09:00 UTC) | — |
| W3 | Backend API routes | ❌ Blocked | — |
| W4 | Frontend stores/services/pages | ❌ Blocked | — |
| W5 | Cross-cutting audits | ❌ Blocked | — |
| W6 | Contract-sync cross-checks | ❌ Blocked | — |
| W7 | Unified consolidated report | ❌ Blocked | — |

## Verified critical findings (so far)

From Wave 1 — see [wave-1-critical-findings.md](./wave-1-critical-findings.md) for full analysis.

**P0 (critical):**
1. Distributed lock heartbeat silent takeover → concurrent pipeline execution (`app/pipeline/distributed_lock.py:70-77`)
2. FK `shots.location_id → locations(location_id)` references non-unique column (`supabase/migrations/007_schema_hardening.sql:14-18`)
3. Silent `admin_client` fallback on user-scoped client failure → privilege elevation (`app/db/repository.py:100-108`)
4. `batch_update_status` non-atomic partial failure (`app/db/repository.py:979-1003`)

**P1 (important):**
5. `service_role` FOR ALL bypasses append-only DENY policies (`005:593-603`)
6. `ProjectRepository.update_project(metadata=...)` overwrites `master_script` column (`app/db/repository.py:489-518`)
7. Default `VITE_WS_URL` fallback points to wrong port (`websocketService.ts:62`)
8. `snakeToCamel` helper defined but not auto-applied (`api.ts:78-91`)
9. Hard `window.location.href` redirect on 401 loses state (`api.ts:295-316`)
10. Lock conflict detection via error-message substring match (`distributed_lock.py:52-59`)
11. Blanket `GRANT ALL ON ALL TABLES` to `authenticated` (`005:27-28`)

**P2 (quality):**
12. Lenient email regex (`001:132`)
13. `ALTER TYPE ADD VALUE` transaction fragility (`008:6-19`)
14. JSONB columns without CHECK constraints (`001:149-167, 274-285`)
15. `ilike` with manual escape + full-scan pattern (`repository.py:404-407, 446-449`)

## To resume the review

Remaining waves 2–7 are defined in `~/.claude/plans/whimsical-scribbling-cookie.md` (section "Remaining Wave Scope"). After the sub-agent usage limit resets, run the plan's "Execution Plan" steps 3–9.
