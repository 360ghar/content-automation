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
| `npm run setup:backend` | Create Python venv and install dependencies |
| `npm run supabase:start` | Start local Supabase instance |
| `npm run supabase:stop` | Stop local Supabase instance |
| `npm run supabase:migrate` | Apply database migrations |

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
