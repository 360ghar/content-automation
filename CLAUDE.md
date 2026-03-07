# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Madnis Media** is an AI-powered agentic video generation platform. Users provide a raw idea, and AI agents transform it through a multi-phase pipeline into a complete video with assets, scripts, voiceover, and final assembly.

### Architecture

This is a **Turborepo monorepo** with:

- `madnis-media/apps/backend` - FastAPI Python backend (port 8000)
- `madnis-media/apps/frontend` - React + TypeScript + Vite frontend (port 3000)
- `madnis-media/packages/shared` - Shared TypeScript types
- `madnis-media/supabase/migrations` - Database migrations
- `.agents/skills/` - Custom Claude Code skills

The backend uses **Supabase** for PostgreSQL database/auth and direct in-process FastAPI orchestration (monolith runtime with WebSocket updates), and integrates with multiple AI providers (OpenAI, Gemini, custom proxies) for text/image/video generation.

## Development Commands

### Root level (from `madnis-media/`)

```bash
# Start both backend and frontend in dev mode
npm run dev

# Start only backend
npm run dev:backend

# Start only frontend
npm run dev:frontend

# Build frontend
npm run build

# Lint frontend
npm run lint

# Test frontend (TypeScript check)
npm run test
```

### Backend (from `madnis-media/apps/backend/`)

```bash
# Setup Python venv (first time)
npm run setup:backend

# Or manually:
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# Run backend directly
uvicorn app.main:app --reload --port 8000

# Run tests
pytest

# Run specific test
pytest tests/test_api_contracts.py::test_auth_signup_includes_frontend_compatible_session_payload

# Lint with ruff
ruff check .
```

### Frontend (from `madnis-media/apps/frontend/`)

```bash
# Dev server (also proxied to /api -> backend:8000)
npm run dev

# Build for production
npm run build

# Type check
tsc --noEmit

# Lint
npm run lint
```

### Database (Supabase)

```bash
# Start local Supabase
supabase start

# Run migrations
supabase db push  # or: npm run db:migrate

# Check migration status
supabase migration list  # or: npm run db:status
```

### Docker

```bash
cd madnis-media
docker-compose up
```

## Pipeline Architecture

The core of the application is the **video generation pipeline** (`app/pipeline/`):

### Phases (in order)

1. **Ideation** - Chat-based idea refinement via `IdeationAgent`
2. **Script Generation** - `ScriptAgent` creates master script with shots, characters, locations
3. **Asset Generation** - AI generates style frames, character refs, backgrounds
4. **Shot Prompt Building** - Builds generation prompts for each shot
5. **Frame Generation** - Generates image frames for each shot
6. **Video Generation** - Converts frames to video clips
7. **Audio Production** - TTS dialogue + music + SFX
8. **Assembly/Export** - FFmpeg combines everything into final video

### Key Files

- `app/pipeline/orchestrator.py` - `PipelineOrchestrator` manages phase execution, state, checkpoints
- `app/pipeline/phases.py` - `Phase` enum and `PhaseHandler` abstract base class
- `app/pipeline/bundle_store.py` - `ProductionBundleStore` persists pipeline state between phases
- `app/agents/` - AI agents (`IdeationAgent`, `ScriptAgent`, `QCAgent`)
- `app/api/routes/pipeline.py` - REST endpoints for pipeline control
- `app/api/routes/ws.py` - WebSocket for real-time progress updates

### Checkpoints

Certain phases require user approval before continuing. The pipeline emits WebSocket events when checkpoints are reached:
- `CHECKPOINT_REACHED` - User must approve/reject
- Frontend stores: `usePipelineStore` handles checkpoint interactions

### Runtime Model (Monolith / In-Process)

The backend is a **single-process monolith**. There is no Redis, Celery, or external task queue. Pipeline processing runs in-process via `asyncio.create_task()` in the `PipelineOrchestrator` singleton.

- When `IdeationChatService` determines confidence is high enough, it calls `start_pipeline_for_project()` which creates an asyncio task
- The task runs `_run_pipeline()` which iterates through phases sequentially
- Each phase emits WebSocket events via `ConnectionManager.broadcast_to_project()`
- Events emitted before any WebSocket client connects are buffered (up to 50 events) and replayed when the first client connects

This means:
- Pipeline processing begins immediately when triggered, with no queue delay
- All state is in-memory plus periodic saves to Supabase (`projects.pipeline_status` JSONB) and local filesystem (`ProductionBundleStore`)
- On server restart, running pipelines are lost (no auto-resume)

## Backend Patterns

### Repository Pattern

All database access goes through repository classes in `app/db/repository.py`:
- `get_project_repository()`, `get_asset_repository()`, etc.
- Return fake implementations in tests (see `tests/conftest.py`)

### AI Provider Abstraction

`app/services/ai_provider_service.py` abstracts multiple AI providers:
- Default: `custom` (localhost:8317 proxy)
- Also supports: `gemini`, `openai`
- Configure via env vars: `AI_DEFAULT_PROVIDER`, `AI_CUSTOM_API_URL`, etc.

### Media Pipeline Service

`app/services/media_pipeline_service.py` handles video/audio generation using external providers (Veo3, ElevenLabs, Suno, FFmpeg).

### WebSocket Events

Real-time updates use WebSocket events (`app/utils/websocket.py`):
- `PHASE_CHANGED`, `PIPELINE_PROGRESS`, `ASSET_GENERATED`
- `SHOT_FAILED`, `CHECKPOINT_REACHED`, `PIPELINE_COMPLETE`

Events emitted before any WebSocket client is connected are buffered per-project (max 50 events). When a client connects, buffered events are replayed immediately after `connection_ack`. This prevents race conditions where pipeline events fire before the frontend's WebSocket connection is established. All events are also logged to server stdout via Python `logging`.

### Error Handling

Custom exceptions in `app/core/exceptions.py`:
- `MadnisMediaException` - base with status_code
- `EmailNotConfirmedError` - specific handling for auth
- Global handlers in `app/main.py`

## Frontend Patterns

### State Management

Uses **Zustand** stores (`src/stores/`):
- `useAuthStore` - Supabase auth session
- `useProjectStore` - Project CRUD
- `useChatStore` - Chat messages during ideation
- `usePipelineStore` - Pipeline state, progress, checkpoints
- `useThemeStore` - Dark/light mode
- `useUIStore` - Toast notifications, modals

### API Client

`src/services/api.ts` provides:
- `api` client with interceptors
- Auto-includes Bearer token from localStorage
- `unwrapResponseData()` for `{ data: T }` envelope responses

### Component Structure

- `src/components/dashboard/` - Project cards, new project modal
- `src/components/chat/` - Chat interface for ideation
- `src/components/pipeline/` - Pipeline dashboard, shots grid, asset gallery
- `src/components/checkpoints/` - Modal dialogs for user approvals
- `src/components/ui/` - Reusable UI components (Radix-based)

### WebSocket Integration

`src/hooks/useWebSocket.ts` connects to `/ws/{project_id}` and dispatches to stores based on event type.

## Database Schema

Key tables (see `madnis-media/supabase/migrations/`):
- **manual/000_drop_and_recreate.sql** - Manual schema reset script (not part of migration chain)
- **001_initial_schema.sql** - Core schema (users, projects, characters, locations, props, shots, assets)
- `users` - Profiles extending Supabase auth
- `projects` - Video projects with JSONB for `creative_brief`, `master_script`, `pipeline_status`
- `chat_messages` - Ideation chat history
- `characters`, `locations`, `props` - Script entities
- `shots` - Individual shot definitions with generation params
- `assets` - Generated media files with QC metadata
- `pipeline_events`, `activity_log` - Event/history tracking

All tables have **RLS policies** ensuring users can only access their own data.

## Testing

Backend tests use **pytest** with fake repositories:
- `tests/conftest.py` provides `client` fixture with all dependencies mocked
- Tests verify API contracts (request/response shapes)
- Example: `test_auth_signup_includes_frontend_compatible_session_payload`

Frontend "tests" are TypeScript compilation via `npm run test`.

## Environment Variables

Backend (`.env` in `apps/backend/`):
- `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_KEY`
- `AI_DEFAULT_PROVIDER`, `AI_CUSTOM_API_URL`
- `OPENAI_API_KEY` (for text agents)

Frontend (`.env` in `apps/frontend/`):
- `VITE_API_URL=http://localhost:8000`
- `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`

## Notes

- Backend runs on port 8000, frontend on 3000
- Frontend proxies `/api` requests to backend
- WebSocket connects to `ws://localhost:8000/ws/{project_id}`
- Pipeline state persists in `projects.pipeline_status` JSONB column
- Assets stored in local `./storage/` or Supabase Storage
