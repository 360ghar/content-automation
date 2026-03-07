# AGENTS.md - Madnis Media Codebase Guide

Guidelines for AI agents working in this repository.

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
    └── migrations/
        ├── (manual) ../manual/000_drop_and_recreate.sql  # Complete schema reset
        ├── 001_initial_schema.sql     # Core tables
        ├── 002_billing_schema.sql     # Billing/subscriptions
        ├── 003_backend_persistence_alignment.sql  # Exports
        └── 004_schema_compatibility_bridge.sql    # Compatibility columns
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

**Required Migrations (all 4):**
1. `001_initial_schema.sql` - Core tables (users, projects, shots, assets, etc.)
2. `002_billing_schema.sql` - Billing tables (subscriptions, invoices, payment methods)
3. `003_backend_persistence_alignment.sql` - Exports table
4. `004_schema_compatibility_bridge.sql` - Compatibility columns (owner_id, name)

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
