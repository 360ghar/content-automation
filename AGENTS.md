# AGENTS.md - Madnis Media Codebase Guide

Guidelines for AI agents working in this repository.

## Repo Map

Use this file as the single agent-facing map for the repo. Start here, then jump directly to the source of truth you need.

### Source Of Truth

| Area | Path | Notes |
|------|------|-------|
| Backend API + contracts | `madnis-media/apps/backend/app/api/` | Route and payload behavior lives here; validate with `apps/backend/tests/test_api_contracts.py` and `apps/backend/tests/test_api_end_to_end.py`. |
| Pipeline orchestration | `madnis-media/apps/backend/app/pipeline/` | Checkpoint, resume, phase boundaries, and orchestration state live here; validate with `test_pipeline_orchestrator.py`, `test_pipeline_optimization_contracts.py`, and `test_pipeline_e2e.py`. |
| Agent services | `madnis-media/apps/backend/app/agents/` and `madnis-media/apps/backend/app/services/` | Ideation, QC, script, and media services often affect API and pipeline contract suites together. |
| Frontend realtime state | `madnis-media/apps/frontend/src/hooks/`, `madnis-media/apps/frontend/src/pages/`, `madnis-media/apps/frontend/src/project-workspace/` | Realtime reducers and workspace state are guarded by `pipelineRealtimeState.test.ts`, `pipelineDashboardState.test.ts`, `state.test.ts`, `websocketService.test.ts`, and `projectSetupFormState.test.ts`. |
| Shared types | `madnis-media/packages/shared/src/` | Changes here can impact both backend contracts and frontend boundary-state handling. |
| Supabase schema | `madnis-media/supabase/migrations/` | Migration chain is the schema source of truth; backend migration contract tests protect it. |
| Manual reset | `madnis-media/supabase/manual/reset_database.sql` | Manual-only reset, never part of the normal migration chain. |

### Change Routing

If you changed a subsystem, run the matching harness first:

| If you changed... | Run... |
|-------------------|--------|
| `madnis-media/apps/frontend/` | `npm run harness:frontend` |
| `madnis-media/apps/backend/app/pipeline/` or `madnis-media/apps/backend/app/agents/` | `npm run harness:backend` |
| `madnis-media/apps/backend/app/api/`, `db/`, `models/`, `schemas/`, or service payload logic | `npm run harness:backend` |
| `madnis-media/packages/shared/` | `npm run harness:changed -- packages/shared/src/...` |
| `madnis-media/supabase/migrations/` or `madnis-media/supabase/manual/` | `npm run harness:changed -- supabase/migrations/...` and `npm run db:verify` |
| Mixed changes or uncertain blast radius | `npm run harness:changed -- <paths...>` followed by any missing targeted suite |

Project creation contract changes need extra care:
- If you touch `POST /projects`, `PATCH /projects`, `/projects/default-config`, or `/projects/{id}/duplicate`, verify both backend contract coverage and the frontend create-flow consumers.
- Per-project generation policy lives in `projects.user_preferences`, but the API boundary should expose typed config, not raw preference bags.
- Keep `GET /projects` lean unless the dashboard explicitly requires a heavier row contract.

### Pipeline Notes That Matter For Agents

- The runtime is a monolith FastAPI server. There is no worker queue or separate orchestration service.
- Pipeline checkpoint and resume behavior is orchestrator-owned in `madnis-media/apps/backend/app/pipeline/orchestrator.py`.
- Realtime status contracts are consumed by the frontend workspace and realtime reducers; backend changes that rename or reshape events need both backend contract coverage and frontend boundary-state coverage.
- Persistent smoke tests live in `madnis-media/apps/backend/tests/test_persistent_contracts.py` and only run when `RUN_PERSISTENT_SMOKE=1`, `TEST_AUTH_TOKEN`, and `TEST_PROJECT_ID` are present. Some reset-password checks also use `TEST_RESET_EMAIL` and `TEST_RESET_TOKEN`.

### Repo Invariants

- Keep helper scripts repo-local under `madnis-media/scripts/`. Do not add parent-relative `../scripts/...` references.
- `AGENTS.md`, `madnis-media/README.md`, and `madnis-media/package.json` are expected to stay in sync with the harness surface. Validate with `npm run harness:drift`.
- The active migration chain is `001_core_schema.sql` through `009_review_fixes.sql`. `supabase/manual/reset_database.sql` is an out-of-band reset script, not a chain migration.
- Backend contract protection is anchored by `test_api_contracts.py`, `test_prd_gap_contracts.py`, `test_pipeline_orchestrator.py`, `test_pipeline_optimization_contracts.py`, `test_pipeline_e2e.py`, and `test_migration_contracts.py`.
- Frontend boundary-state protection is anchored by `pipelineRealtimeState.test.ts`, `pipelineDashboardState.test.ts`, `project-workspace/state.test.ts`, `projectDetailsService.test.ts`, `api.test.ts`, `authService.test.ts`, `websocketService.test.ts`, and `projectSetupFormState.test.ts`.

### Weekly Harness Gardening

- Remove stale command references from `AGENTS.md`, `madnis-media/README.md`, and `madnis-media/package.json`.
- Keep `madnis-media/scripts/harness/scenarios.json` limited to real, high-signal bundles.
- Promote any recurring regression into an existing named harness scenario before adding ad hoc instructions.
- Improve failure output when a check is correct but unclear about what broke or which follow-up command to run.

## Project Overview

Madnis Media is an AI-powered video generation platform with a Python FastAPI backend and React TypeScript frontend.

```
madnis-media/
├── apps/
│   ├── backend/           # FastAPI (Python 3.11+)
│   └── frontend/          # React 18 + TypeScript + Vite
├── packages/
│   └── shared/            # Shared TypeScript types
└── supabase/              # Database migrations (source of truth)
    ├── manual/
    │   └── reset_database.sql         # Complete schema reset (manual only)
    └── migrations/
        ├── 001_core_schema.sql        # Core tables, ENUMs, helper functions
        ├── 002_billing_schema.sql     # Billing/subscriptions
        ├── 003_media_schema.sql       # Exports, pipeline prompts, locks
        ├── 004_audit_schema.sql       # Audit tables and functions
        ├── 005_security_policies.sql  # RLS policies and grants
        ├── 006_storage_setup.sql      # Storage bucket setup
        ├── 007_schema_hardening.sql   # FK constraints, RLS policies, UNIQUE constraints
        ├── 008_enum_and_constraint_fixes.sql  # Enum fixes, invoice/progress CHECK constraints
        └── 009_review_fixes.sql       # Compound shots FK, append-only RLS, JSONB/email CHECK, pg_trgm
```

## Build Commands

### Root (Monorepo)
```bash
npm run dev              # Start backend + frontend concurrently
npm run dev:backend       # FastAPI with hot reload (port 8000)
npm run dev:frontend      # Vite dev server (port 5173)
npm run build             # Build frontend for production
npm run lint              # ESLint on frontend
npm run test              # Frontend typecheck (tsc --noEmit)
```

### Backend (Python)
```bash
cd madnis-media/apps/backend
source venv/bin/activate

# Run all tests
pytest

# Run single test file
pytest tests/test_api_contracts.py

# Run single test function
pytest tests/test_api_contracts.py::test_auth_signup_includes_frontend_compatible_session_payload

# Run with coverage
pytest --cov=app --cov-report=term-missing

# Lint
ruff check .
ruff check --fix .       # Auto-fix

# Format
ruff format .

# Type check
mypy app/
```

### Database (Supabase)

Migrations are in `madnis-media/supabase/migrations/`:

```bash
cd madnis-media

# Start local Supabase
supabase start

# Apply all migrations
supabase db push

# Check migration status
supabase migration list

# Reset database (manual-only; not part of migration chain)
# In Supabase SQL Editor, run: \i supabase/manual/000_drop_and_recreate.sql
```

**Active Migration Chain:**
1. `001_core_schema.sql` - Core tables (users, projects, shots, assets, etc.), ENUMs, helper functions
2. `002_billing_schema.sql` - Billing tables (subscriptions, invoices, payment methods)
3. `003_media_schema.sql` - Exports table, pipeline prompts, pipeline locks
4. `004_audit_schema.sql` - Audit tables (generation_attempts, pipeline_audit_log, prompt_versions, etc.)
5. `005_security_policies.sql` - All RLS policies and role grants (consolidated)
6. `006_storage_setup.sql` - Storage bucket and policies
7. `007_schema_hardening.sql` - FK constraints, RLS policies, UNIQUE constraints
8. `008_enum_and_constraint_fixes.sql` - Enum fixes, invoice/progress CHECK constraints
9. `009_review_fixes.sql` - Compound shots→locations FK, append-only RLS scoping, pipeline_status/email CHECK constraints, pg_trgm index

### Frontend (TypeScript/React)
```bash
cd madnis-media/apps/frontend

# Type check
npm run test             # Actually runs tsc --noEmit

# Lint
npm run lint

# Build
npm run build
```

---

## Python Code Style

### Imports
```python
# Standard library
from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

# Third-party
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

# Local imports (use explicit paths)
from app.core.config import settings
from app.models import Project, ProjectStatus
```

### Type Hints
- Use modern Python 3.11+ syntax: `list[str]`, `dict[str, Any]`, `str | None`
- Always annotate function parameters and return types
- Use `from __future__ import annotations` for forward references

```python
# Correct
def get_items(ids: list[str]) -> dict[str, Any]:
    ...

async def fetch_user(user_id: UUID) -> User | None:
    ...

# Use TypeAlias for complex types
type JSONDict = dict[str, Any]
```

### Pydantic Models
- Inherit from `BaseModel` with `model_config`
- Use `Field()` for validation and defaults
- Use `| None` for optional fields with `= None` default

```python
class ProjectCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    
    name: str = Field(..., min_length=1, max_length=200)
    metadata: ProjectMetadata | None = None
```

### Naming Conventions
- `snake_case` for functions, variables, file names
- `PascalCase` for classes, Pydantic models, enums
- `UPPER_SNAKE_CASE` for constants
- Private module variables: `_cache`, `_db`

### Error Handling
- Use HTTPException for API errors with proper status codes
- Global exception handlers in main.py for unhandled errors
- Log errors before raising

```python
from fastapi import HTTPException, status

raise HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Project not found",
)
```

### Line Length
- Maximum 100 characters
- Ruff enforces this automatically

---

## TypeScript/React Code Style

### Imports
- Use path aliases: `@/components/ui/Button`
- Group: external → internal → relative
- Named exports preferred

```typescript
import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuthStore } from '@/stores/authStore'
import { Button } from '@/components/ui/Button'
import { cn } from '@/lib/utils'
```

### Components
- Functional components with named exports
- Use `forwardRef` when ref forwarding needed
- Interface props with `Props` suffix

```typescript
export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'outline'
  size?: 'sm' | 'md' | 'lg'
  loading?: boolean
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = 'primary', size = 'md', ...props }, ref) => {
    return <button ref={ref} className={cn(baseStyles, className)} {...props} />
  }
)

Button.displayName = 'Button'
```

### State Management
- Zustand for global state in `stores/`
- React Query for server state
- `useState` for local component state

```typescript
// Zustand store pattern
interface AuthState {
  user: User | null
  isAuthenticated: boolean
  login: (email: string, password: string) => Promise<void>
}

export const useAuthStore = create<AuthState>()(
  devtools(
    persist(
      (set, get) => ({
        user: null,
        isAuthenticated: false,
        login: async (email, password) => { ... },
      }),
      { name: 'auth-storage' }
    )
  )
)
```

### TypeScript
- Strict mode enabled
- No `any` unless absolutely necessary (ESLint allows it but avoid)
- Use type imports for types only: `import type { User } from '@/types'`
- Define types in `types/` directory

```typescript
// types/index.ts
export interface User {
  id: string
  email: string
  full_name: string | null
}

export interface Session {
  access_token: string
  refresh_token: string
  expires_at: number
  user: User
}
```

### Styling
- TailwindCSS with custom theme in `tailwind.config.js`
- Use `clsx` + `tailwind-merge` via `cn()` utility
- Dark mode via CSS variables

```typescript
const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs))

// Usage
<div className={cn('base-class', isActive && 'active-class', className)} />
```

### Error Handling
- Use ErrorBoundary for React errors
- Toast notifications for user feedback
- Try-catch in async operations

```typescript
try {
  await apiRequest('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) })
} catch (error) {
  set({ error: error instanceof Error ? error.message : 'Login failed' })
  throw error
}
```

---

## File Naming

| Type | Convention | Example |
|------|------------|---------|
| Python module | `snake_case.py` | `project_store.py` |
| React component | `PascalCase.tsx` | `ProjectCard.tsx` |
| React hook | `camelCase.ts` | `useAuth.ts` |
| Store | `camelCaseStore.ts` | `authStore.ts` |
| Types | `camelCase.ts` | `index.ts` |
| Test (Python) | `test_*.py` | `test_api_contracts.py` |

---

## Environment Variables

Backend (`apps/backend/.env`):
```
SUPABASE_URL=
SUPABASE_KEY=
SUPABASE_SERVICE_KEY=
OPENAI_API_KEY=
OPENAI_BASE_URL=https://api.openai.com/v1
```

Frontend (`apps/frontend/.env`):
```
VITE_SUPABASE_URL=
VITE_SUPABASE_ANON_KEY=
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000
```

---

## Before Committing

1. **Backend**: `ruff check . && mypy app/ && pytest`
2. **Frontend**: `npm run lint && npm run test && npm run build`
3. Never commit `.env` files or secrets

---

## API Documentation

When backend is running:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
