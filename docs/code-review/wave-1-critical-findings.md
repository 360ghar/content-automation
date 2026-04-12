# Wave 1 — Critical Findings (data layer + frontend API client)

_Direct-audit findings after Wave 1 sub-agents timed out / hit usage limit. All entries are verified against current file contents on branch `claude/codebase-review-aba2u`._

**Path convention:** all paths below are relative to the repo root (`madnis-media/…` for application code, `docs/…` for docs). Line references point at the file's state on branch `claude/codebase-review-aba2u` at commit `5ce1b5b`.

Files audited (directly read):

- `madnis-media/supabase/migrations/001_core_schema.sql` (full)
- `madnis-media/supabase/migrations/005_security_policies.sql` (full)
- `madnis-media/supabase/migrations/007_schema_hardening.sql` (full)
- `madnis-media/supabase/migrations/008_enum_and_constraint_fixes.sql` (full)
- `madnis-media/apps/backend/app/pipeline/distributed_lock.py` (full)
- `madnis-media/apps/backend/app/db/supabase.py` (full)
- `madnis-media/apps/backend/app/db/repository.py` (lines 1–260, 370–520, 960–1020)
- `madnis-media/apps/backend/app/api/routes/access.py` (full)
- `madnis-media/apps/backend/app/api/routes/generation.py` (first 100 lines)
- `madnis-media/apps/frontend/src/services/api.ts` (full)
- `madnis-media/apps/frontend/src/services/websocketService.ts` (first 180 lines)

## Summary

Fifteen concrete defects identified: four rated P0 (data-loss / security / privilege escalation), seven P1 (correctness / UX breakage), four P2 (tech debt). The pipeline orchestration layer has the highest density of concurrency hazards. The backend auth layer has a silent-elevation path that turns any malformed token into full service-role access. The migration chain contains one FK that should outright fail to create on a fresh install.

### Remediation status (this branch)

Each finding below carries an explicit `Status:` label so readers can tell at a glance which are fixed, deferred, or still open on the review branch `claude/codebase-review-aba2u`.

| # | Severity | Short title | Status |
|---|---|---|---|
| P0-1 | P0 | Distributed lock heartbeat silent takeover | **fixed** (heartbeat returns bool; stale-window tracking; `PipelineLockLost`; orchestrator asserts ownership at every phase boundary AND runs a background `_lock_heartbeat_loop` that polls `assert_owned()` every `LOCK_STALE_SECONDS/3` seconds during `_run_pipeline`, wired into the phase loop via `asyncio.wait` so a lock-loss cancels the pipeline mid-phase) |
| P0-2 | P0 | `shots.location_id` dangling FK | **fixed** (migration 009 compound FK with PG15 `ON DELETE SET NULL (location_id)`) |
| P0-3 | P0 | Silent admin-client privilege elevation | **fixed** (`_table()` raises `AuthenticationError`) |
| P0-4 | P0 | `batch_update_status` partial failure | **partial** (caller-observable atomicity via `return_exceptions=True` + raise-on-any-failure; SQL-level atomicity still requires a Supabase RPC that wraps the per-row update in one statement) |
| P1-5 | P1 | `service_role` append-only bypass | **fixed** (migration 009 scopes service_role to `SELECT + INSERT`) |
| P1-6 | P1 | `metadata` param overwrites `master_script` | **fixed** (parameter renamed, all callers + fakes updated) |
| P1-7 | P1 | Wrong default `VITE_WS_URL` port | **fixed** (derives from `VITE_API_URL`, normalizes `/ws` suffix) |
| P1-8 | P1 | `snakeToCamel` shape drift | **documented** (discipline codified; not auto-applied because frontend boundary is snake_case) |
| P1-9 | P1 | Hard reload on 401 | **fixed** (`setNavigationCallback` hook in `api.ts` + `AppRouter` registers SPA navigate) |
| P1-10 | P1 | Lock conflict substring match | **fixed** (APIError class + PG 23505 detection in `_is_conflict_error`) |
| P1-11 | P1 | Blanket `GRANT ALL` on `public` | **deferred** (architectural change requiring per-table grant refactor) |
| P2-12 | P2 | Lenient email regex | **fixed** (migration 009 tighter pattern + `VALIDATE CONSTRAINT`) |
| P2-13 | P2 | `ALTER TYPE ADD VALUE` fragility | **documented** (safe as-is today; pattern noted for future migrations) |
| P2-14 | P2 | JSONB without `CHECK` | **partial** (migration 009 validates `projects.pipeline_status` as object; other JSONB fields still unvalidated) |
| P2-15 | P2 | `ilike` full-scan search | **fixed** (migration 009 adds pg_trgm GIN index on `projects.title`) |

---

## P0-1 — Distributed lock heartbeat silent takeover

**File:** `madnis-media/apps/backend/app/pipeline/distributed_lock.py:70-77`

```python
async def heartbeat(self, project_id: UUID) -> None:
    try:
        self._client.admin_client.from_("pipeline_locks").update(
            {"heartbeat_at": datetime.now(timezone.utc).isoformat()}
        ).eq("project_id", str(project_id)).eq("locked_by", self._instance_id).execute()
    except Exception as exc:
        logger.debug("Failed to update lock heartbeat for %s: %s", project_id, exc)
```

**Sequence that produces concurrent execution.**
1. Instance A acquires the lock and starts phase execution.
2. Instance A's process pauses (GC, swap, network stall, long I/O) for > 300s (`LOCK_STALE_SECONDS`).
3. Instance B calls `acquire()`: DELETE stale → INSERT succeeds. B now owns the lock.
4. Instance A resumes. Its next `heartbeat()` updates zero rows because `locked_by = A.instance_id` no longer matches any row. The `UPDATE` succeeds silently with 0 affected rows.
5. **A has no signal that it lost the lock.** A continues executing phases, issuing writes, emitting WebSocket events.
6. Both A and B are running the same pipeline. Writes interleave; state, bundle snapshots, cost tracking diverge.

**Impact.** Duplicate asset generation (double billing for the customer), mutual state corruption via `save_pipeline_state` races, contradictory WebSocket events to the frontend. The orchestrator's in-process `_context_store` prevents this on a single host, but horizontal scale (multiple uvicorn workers or multi-host) makes it reproducible. Given the PRD explicitly describes multi-phase production bundles, multi-host scale is clearly intended.

**Fix direction.** `heartbeat()` must return `bool` based on rows affected and raise `PipelineLockLost` when zero rows were updated. The orchestrator subscribes to that exception, aborts the current phase cleanly, and releases local state.

---

## P0-2 — Dangling FK on `shots.location_id`

**Files:** `madnis-media/supabase/migrations/007_schema_hardening.sql:9-19`, `madnis-media/supabase/migrations/001_core_schema.sql:241-242`

Migration 007 adds:
```sql
ALTER TABLE shots
    ADD CONSTRAINT fk_shots_location
    FOREIGN KEY (location_id) REFERENCES locations(location_id)
    ON DELETE SET NULL;
```

The `locations` table in 001 defines UNIQUE only on the **composite** `(project_id, location_id)`:
```sql
CONSTRAINT uq_locations_project_location_id UNIQUE (project_id, location_id)
```

`locations.location_id` (TEXT) is **not** UNIQUE or a PK on its own. PostgreSQL requires the target of a FOREIGN KEY to have a UNIQUE or PK constraint on those exact columns. **This `ALTER TABLE` will error with `there is no unique constraint matching given keys for referenced table "locations"`** on a fresh install.

**Two possible outcomes, both bad:**
- The migration fails on fresh install → the schema chain is broken at step 7.
- The migration silently doesn't create the FK (wrapped in `DO $$ IF NOT EXISTS` guard) → the referential integrity promise is a lie, and the review later of the schema shows "FK exists" when in fact it doesn't.

**Second-order bug.** Even if the FK worked, it references `location_id` **without project scoping**. A shot in project A could reference a location in project B, enabling cross-tenant data leaks through location metadata.

**Fix direction.** Either (a) add `UNIQUE (location_id)` globally (wrong — it's a per-project business key, so would require UUID generation for cross-project deduplication), or (b) change the FK to a compound one `FOREIGN KEY (project_id, location_id) REFERENCES locations (project_id, location_id)`. Option (b) is correct and matches the existing unique constraint.

---

## P0-3 — Silent privilege elevation on user-scoped client failure

**File:** `madnis-media/apps/backend/app/db/repository.py:85-116`

```python
def _table(self, use_admin: bool = False):
    request_context = get_request_context()
    ...
    if use_admin or request_context.get("use_admin") is True:
        client = self.admin_client
    else:
        access_token = request_context.get("access_token")
        if isinstance(access_token, str) and access_token:
            try:
                client = self._supabase.create_user_scoped_client(access_token)
            except Exception:
                logger.warning(
                    "Failed to build request-scoped Supabase client; "
                    "falling back to admin for background task",
                    extra={"table": self._table_name},
                )
                client = self.admin_client          # ← privilege elevation
        else:
            client = self.client                    # anon
    return client.table(self._table_name)
```

**Problem.** If `create_user_scoped_client` raises (token format error, Supabase client bug, transient failure), the code falls back to `admin_client` which **bypasses RLS**. A request handler supposed to run scoped to user A now executes as service-role, reading/writing **any** user's data. The only signal is a WARNING log — no 401, no token refresh, no user-facing error.

**Attack surface.** A crafted Authorization header that is accepted by `get_request_context` (stored as the `access_token` field) but rejected by `postgrest.auth()` → any subsequent repository call runs with admin privileges. The same pattern would be triggered by any network flap during token validation.

**Fix direction.** On `create_user_scoped_client` failure, raise `AuthenticationError` rather than falling back. Reserve admin-client access for explicit `use_admin=True` paths that are only called from trusted background tasks with a guarded caller chain.

---

## P0-4 — `batch_update_status` non-atomic partial failure

**File:** `madnis-media/apps/backend/app/db/repository.py:979-1003`

```python
async def batch_update_status(
    self,
    asset_ids: list[UUID],
    status_value: str,
) -> list[dict[str, Any]]:
    sem = asyncio.Semaphore(10)

    async def _update_one(asset_id: UUID) -> dict[str, Any]:
        async with sem:
            return await self.update_asset(asset_id, {"status": status_value})

    try:
        return list(await asyncio.gather(*[_update_one(aid) for aid in asset_ids]))
    except Exception as e:
        self._log_exception(...)
        raise self._repository_error(...) from e
```

**Problem.** `asyncio.gather` defaults to `return_exceptions=False`: the first exception fails the future, but the other tasks are **not cancelled** (gather only cancels on explicit cancellation). Some updates already hit the DB; others are in flight and may still succeed before the caller handles the exception. Result: the `assets` table is left in an inconsistent state — some approved, some not — and the caller has no way to know which succeeded.

**Impact.** Checkpoint-approval flows that batch-approve all pending assets: if a middle write fails (transient network, RLS reject, enum mismatch), the project ends up with half-approved assets. The orchestrator's reconciliation logic cannot distinguish "approved" from "pending_approval" cleanly, so the pipeline may silently re-approve or silently skip real work.

**Fix direction.** Either:
1. Use a single `UPDATE assets SET status = $1 WHERE id = ANY($2)` via RPC / raw SQL (atomic in a single statement).
2. Use `return_exceptions=True`, gather results, and return `{successes: [...], failures: [...]}` so callers can retry only the failures.

---

## P1-5 — `service_role` bypasses append-only invariant

**Files:** `madnis-media/supabase/migrations/005_security_policies.sql:593-603`, `madnis-media/supabase/migrations/007_schema_hardening.sql:49-93`

007 adds DENY policies:
```sql
CREATE POLICY "pipeline_events_deny_update" ON pipeline_events FOR UPDATE USING (false);
CREATE POLICY "pipeline_events_deny_delete" ON pipeline_events FOR DELETE USING (false);
```

005 adds permissive service_role policies:
```sql
CREATE POLICY "pipeline_events_service_role_all" ON pipeline_events
    FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE POLICY "activity_log_service_role_all" ON activity_log
    FOR ALL TO service_role USING (true) WITH CHECK (true);
```

When multiple RLS policies apply to the same role and action, PostgreSQL uses **permissive OR**: the row is accessible if any matching policy returns true. The service_role policy returns `true` unconditionally for ALL actions including UPDATE and DELETE. The "deny" policy returns `false`, which OR'd with `true` is still `true` for service_role → the append-only invariant is broken whenever the backend uses the admin client.

Note: there is **no** `conversation_messages_service_role_all` in 005, so the DENY on conversation_messages is enforceable at the DB level even for service_role. But `pipeline_events` and `activity_log` leak.

**Impact.** Any backend code path running via the admin client can silently UPDATE or DELETE pipeline events and activity log entries, violating the audit-log guarantee the schema design implies.

**Fix direction.** Either (a) drop the `FOR ALL` grant on append-only tables and replace with explicit `FOR SELECT` and `FOR INSERT` policies for service_role, or (b) enforce the append-only invariant in Python by wrapping the repositories behind an interface that only exposes insert/select.

---

## P1-6 — `update_project(metadata=...)` overwrites `master_script`

**File:** `madnis-media/apps/backend/app/db/repository.py:489-518`

```python
async def update_project(
    self,
    project_id: UUID,
    name: str | None = None,
    description: str | None = None,
    status_value: str | None = None,
    metadata: dict[str, Any] | None = None,          # ← misleading
    user_preferences: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ...
    if metadata is not None:
        payload["master_script"] = metadata          # ← writes to WRONG column
```

Same bug in `create_project` at line 482.

**Impact.** A caller who reads the parameter as "project metadata" (a generic tag bag) will unwittingly overwrite the `master_script` JSONB column — which stores the character definitions, locations, props, shots, and the entire generation state for phases 1–7. `update_project(project_id, metadata={"note": "updated"})` wipes the entire pipeline state.

**Fix direction.** Rename the parameter to `master_script` (or `script`) in both methods. If a separate `metadata` column is actually needed, add it to the `projects` table in a new migration; otherwise remove the parameter.

---

## P1-7 — Frontend default WebSocket URL points to the wrong port

**File:** `madnis-media/apps/frontend/src/services/websocketService.ts:62`

```ts
const wsUrl = import.meta.env?.VITE_WS_URL || 'ws://localhost:3000/ws'
```

The backend runs on port **8000**, and `vite.config.ts` proxies `/api` → `http://localhost:8000`. Dev users who forget to set `VITE_WS_URL` will connect to port 3000 (the frontend's own dev server), which has no `/ws` endpoint. The reconnection logic (max 5 attempts) will exhaust silently with no user-facing error beyond an "error" status.

**Fix direction.** Change default to `'ws://localhost:8000/ws'`. Consider also deriving from `VITE_API_URL` (swap `http` → `ws`) so dev defaults track the backend URL automatically.

---

## P1-8 — `snakeToCamel` defined but not auto-applied

**File:** `madnis-media/apps/frontend/src/services/api.ts:78-91`

```ts
export function snakeToCamel(obj: unknown): unknown { /* recursive */ }
```

The function is exported and available, but `ApiClient.parseResponse` (line 145) calls `response.json()` directly and does **not** pass the result through `snakeToCamel`. Each downstream service (authService, projectService, assetService, etc.) decides individually whether to apply the conversion. This creates shape drift:
- `projectStore.normalizeProject` uses explicit normalization.
- `assetService` uses manual status normalization but no case conversion.
- Other stores consume raw snake_case without any indication.

**Impact.** Refactoring a backend response to add a new field silently produces `undefined` in the frontend if the consuming store forgot to normalize. TypeScript types don't catch it because the response is parsed as `unknown`.

**Fix direction.** Pick one discipline and enforce it: either (a) apply `snakeToCamel` uniformly in `parseResponse` with a type-level conversion mapping so TS types stay correct, or (b) delete the helper and document that all boundary types use snake_case, matching the backend.

---

## P1-9 — Hard page reload on 401 loses in-progress state

**File:** `madnis-media/apps/frontend/src/services/api.ts:295-316`

```ts
function handleExpiredSession(): void {
  useAuthStore.setState({ /* clear */ })
  ...
  if (typeof window !== 'undefined') {
    window.location.href = '/login'          // ← full reload
  }
}
```

When a user's token expires mid-edit (halfway through brief editing, prompt regeneration, or a long upload), the response interceptor clears auth state and forces a full-page reload to `/login`. Any unsaved edits, partially-composed chat message, or in-progress upload is lost. No confirmation dialog.

**Fix direction.** Use `react-router`'s `navigate('/login')` to preserve the SPA session, and optionally stash in-progress form state in `sessionStorage` keyed by URL so the user can resume after re-login.

---

## P1-10 — Lock conflict detection via error-message substring match

**File:** `madnis-media/apps/backend/app/pipeline/distributed_lock.py:52-59`

```python
except Exception as exc:
    exc_str = str(exc).lower()
    if "duplicate" in exc_str or "conflict" in exc_str or "unique" in exc_str:
        logger.debug("Pipeline lock held by another instance for %s", project_id)
        return False
    logger.warning("Failed to acquire pipeline lock for %s: %s", project_id, exc)
    return False
```

**Two problems.**
1. **Fragile detection.** The check depends on Supabase / PostgREST error-message format. If the message changes (library upgrade, i18n), genuine conflicts will be mis-classified as "other errors" and `return False` still fires — but with a WARNING log and no retry.
2. **Silent degradation.** Any error (network, auth, serialization) results in `return False`, which the orchestrator interprets as "another instance holds the lock." The project ends up stuck with no visible failure.

**Fix direction.** Catch `PostgrestError` (or whatever Supabase exposes) specifically and check the HTTP status code (`409 Conflict`) rather than message strings. Distinguish transient failures (retry with backoff) from genuine conflicts (wait + retry once, then surface).

---

## P1-11 — Blanket GRANT on all tables

**File:** `madnis-media/supabase/migrations/005_security_policies.sql:27-28, 38-45`

```sql
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO service_role;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO authenticated;
```

Combined, any table added to the `public` schema automatically receives full CRUD grants for all authenticated users. RLS must be explicitly enabled on each new table for this to be safe. If a developer creates a new table and forgets `ALTER TABLE x ENABLE ROW LEVEL SECURITY`, the table is open to any logged-in user.

**Fix direction.** Revoke the blanket grants. Grant per-table alongside each policy definition. Add a CI lint check that fails if a new table doesn't enable RLS.

---

## P2-12 — Lenient email regex

**File:** `madnis-media/supabase/migrations/001_core_schema.sql:132`

```sql
CONSTRAINT chk_users_email CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')
```

Allows `foo..bar@baz.com` and other edge-case strings that most email validators reject. Low risk; mainly cosmetic. The auth layer re-validates via Supabase so this is belt-and-braces anyway.

---

## P2-13 — `ALTER TYPE ADD VALUE` transaction constraint

**File:** `madnis-media/supabase/migrations/008_enum_and_constraint_fixes.sql:6-19`

PostgreSQL documents that `ALTER TYPE ... ADD VALUE` cannot be followed by uses of the new value in the same transaction. `supabase db push` wraps each migration file in a transaction. In 008 today, nothing downstream uses the new `message_role='ai'` or `export_status='complete'` values — safe as of this commit. But the pattern is fragile for future edits: adding a single `INSERT ... 'ai'` statement after the `ADD VALUE` in the same file would fail at migration time.

**Fix direction.** Split enum additions into a dedicated migration file that contains only `ALTER TYPE ADD VALUE` statements; any usage goes in a subsequent migration.

---

## P2-14 — JSONB columns without schema validation

**Files:** `madnis-media/supabase/migrations/001_core_schema.sql:149-167, 204-213, 274-285, 313-330`, `madnis-media/supabase/migrations/003_media_schema.sql`

Unvalidated JSONB columns (no `CHECK (jsonb_typeof(...) = 'object')`, no required-key assertions):
- `projects.idea_document`, `creative_brief`, `master_script`, `user_preferences`, `pipeline_status`
- `users.preferences`
- `characters.demographics`, `facial_features`, `hair`, `default_costume`, `costume_variations`, `voice_profile`, `personality_traits`
- `assets.metadata`, `qc_history`
- `shots.characters_present`, `dialogue`, `generation_strategy`, `sfx_cues`, `metadata`
- `pipeline_prompts.metadata`, `pipeline_events.payload`, `activity_log.details`

All validation is in Pydantic at the service boundary. A direct DB write (migration, backfill script, SQL console) can corrupt any of them. `pipeline_status` is particularly risky because the orchestrator's state machine depends on its shape.

**Fix direction.** For the highest-traffic, most-schema-stable fields (especially `pipeline_status`), add CHECK constraints on `jsonb_typeof` and required top-level keys. For others, document Pydantic as authoritative and run a scheduled validator that flags drift.

---

## P2-15 — `ilike` with manual escape and full-scan pattern

**File:** `madnis-media/apps/backend/app/db/repository.py:404-407, 446-449`

```python
if search:
    escaped_search = (
        search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    )
    query = query.ilike("title", f"%{escaped_search}%")
```

The escape order is correct today: `\\` must come first so subsequent `\%` escapes aren't re-escaped. Any future reorder silently breaks it. Separately, `ilike` with leading `%` cannot use a B-tree index → full scan on every dashboard search. Fine at prototype scale, painful at ~10k+ projects per user.

**Fix direction.** Replace with `to_tsvector('english', title)` + `websearch_to_tsquery(...)` GIN index, or a `pg_trgm` GIN index for fuzzy `ilike`.
