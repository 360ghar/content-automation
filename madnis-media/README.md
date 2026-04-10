# Madnis Media

A modern content generation platform with AI-powered content creation, real-time collaboration, and comprehensive media management.

## Features

- AI-powered content generation with multiple LLM support
- Real-time collaboration with WebSocket updates
- Project and media management
- Template system for content workflows
- Supabase integration for authentication and database

## Prerequisites

- **Python 3.11+** - Backend runtime
- **Node.js 18+** - Frontend build tools
- **Supabase CLI** - Local database development
- **Docker & Docker Compose** - Containerized deployment (optional)

## Setup Instructions

### 1. Clone and Install Dependencies

```bash
# Install Node.js dependencies
npm install

# Setup Python virtual environment
npm run setup:backend
```

### 2. Configure Environment Variables

Create `.env` files in the root and app directories:

**Root `.env`:**
```env
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_anon_key
SUPABASE_SERVICE_KEY=your_supabase_service_key
OPENAI_API_KEY=your_openai_api_key
OPENAI_BASE_URL=https://api.openai.com/v1
```

**apps/backend/.env:**
```env
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_anon_key
SUPABASE_SERVICE_KEY=your_supabase_service_key
OPENAI_API_KEY=your_openai_api_key
OPENAI_BASE_URL=https://api.openai.com/v1
```

**apps/frontend/.env:**
```env
VITE_SUPABASE_URL=your_supabase_url
VITE_SUPABASE_ANON_KEY=your_supabase_anon_key
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000
```

### 3. Initialize Supabase

```bash
# Start local Supabase
npm run supabase:start

# Run migrations
npm run supabase:migrate
```

## Running Locally

### Development Mode

```bash
# Run both backend and frontend
npm run dev

# Or run separately:
npm run dev:backend  # Backend on http://localhost:8000
npm run dev:frontend # Frontend on http://localhost:5173
```

### Docker Mode

```bash
docker-compose up --build
```

## Project Creation Defaults

New projects are created through a shared setup flow before generation starts. The backend currently supports these project-level generation settings on `POST /projects`:

- `aspect_ratio`
- `resolution`
- `frame_rate`
- `target_duration`
- `target_stage`
- `skip_audio`
- `qc_required`
- `require_approval`

System defaults for `qc_required` and `require_approval` are controlled by backend env vars:

- `PROJECT_DEFAULT_QC_REQUIRED`
- `PROJECT_DEFAULT_REQUIRE_APPROVAL`

The runtime still uses the global `QC_ENABLED` flag as a master capability switch, so effective QC only runs when both `QC_ENABLED` and per-project `qc_required` are true.

## Project Structure

```
madnis-media/
├── apps/
│   ├── backend/           # FastAPI application
│   │   ├── app/
│   │   │   ├── api/       # API routes
│   │   │   ├── core/      # Core configuration
│   │   │   ├── models/    # Database models
│   │   │   ├── schemas/   # Pydantic schemas
│   │   │   └── services/  # Business logic
│   │   └── tests/         # Backend tests
│   └── frontend/          # React application
│       ├── src/
│       │   ├── components/    # React components
│       │   ├── hooks/         # Custom hooks
│       │   ├── pages/         # Page components
│       │   ├── services/      # API services
│       │   ├── stores/        # Zustand stores
│       │   └── types/         # TypeScript types
│       └── dist/           # Build output
├── packages/
│   └── shared/            # Shared TypeScript types
└── supabase/
    └── migrations/        # Database migrations
```

## Available Scripts

| Script | Description |
|--------|-------------|
| `npm run dev` | Start both backend and frontend in development mode |
| `npm run dev:backend` | Start FastAPI backend with hot reload |
| `npm run dev:frontend` | Start Vite dev server for frontend |
| `npm run build` | Build frontend for production |
| `npm run lint` | Run ESLint on frontend code |
| `npm run test` | Run frontend tests |
| `npm run harness:backend` | Run backend API, pipeline, and migration harness bundles |
| `npm run harness:frontend` | Run frontend lint, typecheck, and boundary-state harness bundle |
| `npm run harness:smoke` | Run persistent smoke checks when required env vars are present |
| `npm run harness:changed -- <paths...>` | Select harness bundles from changed repo paths |
| `npm run harness:drift` | Fail when `package.json`, `README.md`, `AGENTS.md`, or harness scenarios drift |
| `npm run setup:backend` | Create Python venv and install dependencies |
| `npm run supabase:start` | Start local Supabase instance |
| `npm run supabase:stop` | Stop local Supabase instance |
| `npm run supabase:migrate` | Apply database migrations |
| `npm run db:migrate` | Apply migrations via the local repo-owned helper |
| `npm run db:status` | Show migration status via the local repo-owned helper |
| `npm run db:verify` | Run migration contract tests |

## Harness Workflow

Use the harness commands when you want one obvious entrypoint instead of rediscovering the repo:

```bash
# Full backend contract surface
npm run harness:backend

# Frontend lint, typecheck, and realtime boundary-state checks
npm run harness:frontend

# Path-driven selection for focused validation
npm run harness:changed -- apps/backend/app/pipeline/orchestrator.py

# Persistent smoke checks (requires live env vars)
RUN_PERSISTENT_SMOKE=1 TEST_AUTH_TOKEN=... TEST_PROJECT_ID=... npm run harness:smoke

# Repo-surface drift checks
npm run harness:drift
```

## API Documentation

Once the backend is running, access the interactive API docs:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Tech Stack

**Backend:**
- FastAPI
- Supabase (PostgreSQL)
- OpenAI API

## Processing Architecture

- Monolith FastAPI runtime (no Redis/Celery/worker queue)
- Chat-driven ideation starts processing directly in the FastAPI server
- Real-time state/debug updates are pushed over project WebSocket channels

**Frontend:**
- React 18
- TypeScript
- Vite
- TailwindCSS
- Zustand
- React Query

## License

MIT License - See LICENSE file for details.
