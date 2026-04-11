# Wave 0 — Repo Topology & Conventions Cheat Sheet

_Shared context for all subsequent review waves. Produced by Wave 0 Explore agent._

## 1. Tech stack

| Component | Version | Notes |
|-----------|---------|-------|
| Python | 3.11+ | Backend runtime (pyproject.toml requires-python) |
| Node | 18+ | npm@10.0.0 |
| TypeScript | 5.2.2 | strict mode |
| FastAPI | ≥0.109.0 | backend HTTP |
| Uvicorn | ≥0.27.0 | ASGI server |
| React | 18.2.0 | frontend |
| Vite | 5.0.8 | frontend bundler |
| Pydantic | ≥2.5.0 | backend validation |
| Pydantic-AI | ≥0.0.1 | structured-output agents |
| Supabase (py) | ≥2.3.0 | backend client |
| Supabase (js) | ≥2.39.0 | frontend client |
| OpenAI SDK | ≥1.12.0 | AI provider |
| Zustand | 4.5.0 | frontend state |
| React Query | 5.17.0 | server state |
| TailwindCSS | 3.4.0 | styling |

## 2. Entrypoints

### Backend (`apps/backend/app/main.py`)
- FastAPI app with lifespan context manager (main.py:144–226). Startup restores pipelines from ProductionBundleStore; shutdown cancels tasks, closes WebSocket manager.
- Middleware stack (outer → inner):
  - `CORSMiddleware` (main.py:237–243) — origins from `settings.cors_origins_list`, credentials=True
  - Request logging (main.py:246–288) — method/path/status/duration, project_id hint, skips OPTIONS
  - Rate limiting (main.py:290–319) — per-user-id / IP; skips `/health`, `/ws/*`
  - Request context (main.py:322–333) — tracks request_id, adds `X-Request-ID`
- Exception handlers (main.py:336–461): ValueError → HTTPException → RequestValidationError → MadnisMediaException → EmailNotConfirmedError
- Routers mounted (main.py:463–464): auth, projects, chat, pipeline, assets, shots, export, billing, generation, ws (10 total: 9 HTTP + 1 WS). `access.py` is a helper module (`ensure_project_access`), not a router.

### Frontend (`apps/frontend/src/main.tsx`)
- React 18 root render with provider stack: ErrorBoundary → ThemeProvider → QueryClientProvider → App → Toaster
- QueryClient: staleTime=5m, retry=1, no refetch on window focus
- Router via `AppRouter` (`src/app/AppRouter`)
- Vite dev server proxies `/api` → `http://localhost:8000` (vite.config.ts:14–21)

## 3. Shared type surface

### `packages/shared/src/types/index.ts` — cross-boundary types

| Type | BE | FE | Notes |
|---|---|---|---|
| `ProjectConfig` | ✓ | ✓ | aspect_ratio, target_resolution, frame_rate, target_duration, target_stage, skip_audio, qc_required, require_approval |
| `Project` | ✓ | ✓ | id, name, description, status, config, timestamps |
| `ProjectStatus` enum | ✓ | ✓ | 14 values (DRAFT…FAILED) |
| `Pipeline` | ✓ | ✓ | id, project_id, status, current_phase |
| `PipelineStatus` enum | ✓ | ✓ | 9 values |
| `PipelinePhase` enum | ✓ | ✓ | 8 values (IDEATION…ASSEMBLY_EXPORT) |
| `PIPELINE_PHASE_ORDER` | ✓ | ✓ | ordered phase array |
| `Asset` | ✓ | ✓ | id, project_id, type, url, thumbnail, status, metadata, shot_id, character_id, location_id |
| `AssetType` / `AssetTypeValue` | ✓ | ✓ | 5 base + 11 extended values |
| `ChatMessage` / `ChatRole` | ✓ | ✓ | role includes deprecated `AI` alias |
| `ShotDefinition` | ✓ | ✓ | camera angle/movement, dialogue, metadata |
| `GenerationAttempt` / `GenerationStatus` | ✓ | ✓ | 13-value status union |
| `WebSocketEventType` | ✓ | ✓ | 25+ event types |
| `Domain`, `AuditLogEntry` | ✓ | partial | |

### `packages/contracts/src/pipeline/types.ts` — frontend-only
UI dashboard types (Shot, Asset, Phase, Prompt, AudioTrack, Activity, Dialogue). **Not imported by backend.** Parallel type definitions coexist with `@madnis-media/shared`.

## 4. Naming conventions

| Category | Pattern | Example |
|---|---|---|
| Python functions/vars | snake_case | `get_project_by_id` |
| Python classes/enums | PascalCase | `PipelineOrchestrator` |
| Python constants | UPPER_SNAKE | `AI_DEFAULT_PROVIDER` |
| TS functions/vars | camelCase | `getProject` |
| TS components | PascalCase | `ProjectCard` |
| TS enums | PascalCase keys, lowercase string values | `ProjectStatus.DRAFT = 'draft'` |
| Python files | snake_case.py | `ai_provider_service.py` |
| TS files | camelCase.ts / PascalCase.tsx | `useAuth.ts`, `ProjectCard.tsx` |
| API paths | lowercase | `/projects`, `/auth/me` |
| Env vars | UPPER_SNAKE | `SUPABASE_URL` |

**Conversion boundaries:**
- Postgres stores enum values as `lowercase_snake` strings; Pydantic deserializes to PascalCase Python enums.
- Frontend receives snake_case JSON; `api.ts` has optional recursive `snakeToCamel` conversion (not universally applied).

## 5. Commands

### Root
- `npm run dev` — backend + frontend concurrently (turbo)
- `npm run dev:backend` — uvicorn :8000 with reload
- `npm run dev:frontend` — vite :3000
- `npm run build` / `npm run lint` / `npm run test` (test = tsc --noEmit)
- `npm run harness:backend` — pytest bundles
- `npm run harness:frontend` — eslint + tsc + boundary-state suites
- `npm run harness:smoke` — persistent smoke (requires setting `RUN_PERSISTENT_SMOKE=1`, `TEST_AUTH_TOKEN`, and `TEST_PROJECT_ID` in the env)
- `npm run harness:changed -- <paths>` — selective
- `npm run harness:drift` — surface consistency
- `npm run db:migrate`, `npm run db:verify`, `npm run supabase:start`

### Backend
- `pytest`, `pytest tests/test_api_contracts.py`, `pytest tests/test_pipeline_orchestrator.py`
- `ruff check .`, `ruff format .`, `mypy app/`

### Frontend
- `npm run test` = `tsc --noEmit`
- `npm run test:boundary-status` — Node test runner on `.test.ts`
- `npm run lint` (max-warnings=0)
- `npm run build`

## 6. Environment variables

### Backend required in prod
- `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_KEY`

### Backend optional (AI/media)
- Text: `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`, `AI_DEFAULT_PROVIDER` (custom/gemini/openai), `AI_CUSTOM_*`, `AI_GEMINI_*`, `AI_OPENAI_*`
- Agent timeouts: `AI_AGENT_IDEATION_TIMEOUT=60`, `AI_AGENT_SCRIPT_TIMEOUT=300`, `AI_AGENT_QC_TIMEOUT=120`
- Video: `VIDEO_PROVIDER_API_URL/KEY`, `VEO3_API_URL/KEY`
- Audio: `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `SUNO_API_URL/KEY`, `AUDIO_SFX_API_URL`
- Assembly: `ASSEMBLY_USE_LOCAL_FFMPEG=true`, `ASSEMBLY_FFMPEG_BIN=ffmpeg`, `ASSEMBLY_TRANSITION_DURATION=0.35`
- QC/pipeline: `QC_ENABLED=false`, `PROJECT_DEFAULT_QC_REQUIRED=false`, `PROJECT_DEFAULT_REQUIRE_APPROVAL=false`, `IDEATION_CONFIDENCE_THRESHOLD=0.7`, `QC_FRAME_MIN_SCORE=60`, `QC_VIDEO_MIN_SCORE=50`, `PIPELINE_MAX_RETRIES=3`, `PIPELINE_OVERALL_TIMEOUT=3600`, `PIPELINE_AUTO_RESUME_ON_STARTUP=true`
- Logging: `LOG_FILE_ENABLED`, `LOG_FILE_PATH`, `LOG_SESSION_FILE_ENABLED`, `LOG_FILE_LEVEL=INFO`
- App: `APP_ENV`, `DEBUG`, `SECRET_KEY`, `CORS_ORIGINS` (JSON list or CSV, default `[http://localhost:3000, http://localhost:5173]`)

### Frontend
- `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_URL=http://localhost:8000`, `VITE_WS_URL=ws://localhost:8000/ws` (the `/ws` suffix is required; the frontend appends it if missing, but specifying it explicitly avoids ambiguity in env files)

## 7. Docker

`docker-compose.yml`:
- **backend**: port 8000, built from `apps/backend/Dockerfile`, runs `uv run uvicorn app.main:app --reload`, mounts `/app` + `/app/storage`
- **frontend**: port 3000 (→80), built from `apps/frontend/Dockerfile`, depends_on backend, receives VITE_* env

## 8. Gotchas

| Issue | Location | Notes |
|---|---|---|
| Parallel type packages | `packages/shared/` + `packages/contracts/` | Frontend workspace uses contracts; backend never imports it. Risk of drift. |
| Enum string values | All migrations + shared enums | Postgres stores lowercase strings; Pydantic enums use PascalCase keys. Any mismatch = runtime error. |
| Monolith runtime | `app/pipeline/orchestrator.py` | In-process asyncio.create_task, no Redis/Celery. On restart, running pipelines rely on bundle-store restore. |
| WebSocket event buffering | `app/utils/websocket.py` | Pre-connect events buffered (max 50/project), replayed on connect. |
| Repository pattern | `app/db/repository.py` | All DB access through repo classes; tests inject fakes. |
| AI provider abstraction | `app/services/ai_provider_service.py` | `custom`/`gemini`/`openai`; text agents use OpenAI SDK directly |
| Rate limiting | `app/core/rate_limit.py` | Per user_id → token hash → IP fallback |
| CORS in source | `app/core/config.py:47` | Defaults only; override via env |
| Vite proxy | `apps/frontend/vite.config.ts:16-20` | `/api` → 8000 in dev; prod needs reverse proxy |
| Pydantic-AI text agents | `app/agents/` | Requires OpenAI-compatible provider |
| TS path aliases | `tsconfig.json:19-23` | `@/*` → `./src/*`; `@madnis-media/shared`, `@madnis-media/contracts` |
| Auto-resume pipelines | `app/core/startup_restore.py` | If `PIPELINE_AUTO_RESUME_ON_STARTUP=true`, restores paused/running pipelines from bundle store |

## 9. Quick project tree

```text
madnis-media/
├── apps/
│   ├── backend/app/
│   │   ├── api/routes/         # 10 routers (9 HTTP + ws); access.py is a helper
│   │   ├── core/               # config, exceptions, rate_limit, security
│   │   ├── pipeline/           # orchestrator, phases, bundle_store, distributed_lock
│   │   ├── agents/             # IdeationAgent, ScriptAgent, QCAgent
│   │   ├── services/           # ai_provider, media_pipeline, image_generation, billing, etc.
│   │   ├── db/                 # repository, row_mappers, supabase, protocols
│   │   ├── models/domain.py    # shared domain models
│   │   ├── utils/              # websocket, logger, request_context
│   │   └── main.py
│   └── frontend/src/
│       ├── main.tsx, App.tsx
│       ├── components/         # ui, layout, dashboard, pipeline, chat, checkpoints, etc.
│       ├── pages/              # 18 pages incl. auth/, ProjectWorkspace, Settings
│       ├── services/           # api, authService, pipelineService, websocketService, etc.
│       ├── stores/             # 8 Zustand stores
│       ├── features/pipeline/  # realtime reducer, useProjectDetails
│       └── features/workspace/ # useProjectWorkspace
├── packages/shared/            # cross-boundary TS types
├── packages/contracts/         # frontend-only pipeline types
└── supabase/migrations/        # 001..009
```
