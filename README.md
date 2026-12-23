# Silo

A personal, modular sandbox for tinkering with full-stack architecture, bounded agentic workflows, and Domain-Driven Design (DDD) over time.

Each feature lives in its own isolated bounded context ("silo"), making it easy to experiment with new patterns—like CQRS, Event Sourcing, or Server-Driven UI—without coupling the rest of the codebase.

## Stack

- **Frontend (`frontend/`)**: Angular + CopilotKit
- **Backend (`backend/`)**: Python, FastAPI, Pydantic, PostgreSQL
- **Internal Console (`streamlit/`)**: Streamlit (evals, prompt testing, event/DB inspection)
- **Infrastructure**: Docker Compose (full-stack services + PostgreSQL 19)

## Repository Layout

```text
silo/
├── frontend/                    # Angular + CopilotKit
│   └── src/app/
│       ├── core/                # Auth, API client, global layout
│       └── features/            # Mirrors backend bounded contexts 1:1
│           └── <context>/       # Single active vertical slice first (currently notes/)
├── backend/                     # FastAPI + Pydantic + Postgres
│   └── app/
│       ├── core/                # DB engine, config, base domain events, exceptions
│       ├── contexts/            # Bounded contexts (the actual "silos")
│       │   └── <context>/       # Currently notes/
│       │       ├── domain/      # Entities, Value Objects, Aggregates, Domain Events
│       │       ├── app/         # Use cases / command & query handlers (CQRS-ready)
│       │       ├── infra/       # SQLAlchemy models, repositories, LLM/tool adapters
│       │       └── api/         # FastAPI routers, Pydantic DTOs, CopilotKit actions/tools
│       └── main.py              # Composes routers & CopilotKit endpoints
├── streamlit/                   # Streamlit internal console
│   ├── app.py                   # Entry point
│   └── pages/                   # Evals, prompt tests, event log / DB inspector
├── ARCHITECTURE.md              # Architecture overview & DDD layer mapping
├── .env.example                 # Default environment variables for Docker Compose
└── docker-compose.yml           # Full-stack Compose setup (Postgres, backend, frontend, streamlit)
```

## Architecture (DDD Layers)

Each bounded context under `backend/app/contexts/<context>/` is split into four layers (see [ARCHITECTURE.md](ARCHITECTURE.md) for more detail):

- **`domain/`** — Pure Python and Pydantic (frozen models for Value Objects; models/dataclasses for Entities and Aggregates). Zero FastAPI, SQLAlchemy, or LLM imports. Keeps core business rules deterministic and unit-testable.
- **`app/`** — Orchestrates use cases (e.g., command and query handlers). Defines repository interfaces using `Protocol` or ABCs so infrastructure stays swappable. Clean seam for CQRS and Event Sourcing.
- **`infra/`** — Concrete PostgreSQL/SQLAlchemy repositories, Alembic migrations, and external/LLM adapters.
- **`api/`** — Thin FastAPI routers validating HTTP input via Pydantic DTOs and delegating to `app/` handlers. CopilotKit agent actions/tools sit here and invoke the same application handlers as REST endpoints so AI behavior stays bounded to domain rules.

## Ground Rules

- **Strict context boundaries**: Context A never imports directly from Context B's `infra/` or database tables. Communicate across contexts via domain events or application-layer contracts.
- **One Postgres schema per context**: Namespace tables (`<context>.<table>`) to enforce separation at the database level while running on a single PostgreSQL container.
- **Build in vertical slices**: Don't pre-create empty contexts. Wire one thin slice all the way from `domain/` to Angular + CopilotKit before adding the next.

## Local Development

### Option A: Run the Full Stack with Docker Compose

```bash
# Copy default env vars if you want to customize ports or credentials
cp .env.example .env

# Build and start Postgres 19, backend (8000), frontend (4200), and streamlit (8501)
docker compose up --build

# Optional: include self-hosted open-source Langfuse on http://localhost:3000
# (auto-provisions local keys pk-lf-silo-local / sk-lf-silo-local)
docker compose --profile langfuse up -d
```

### Option B: Run Services Individually

#### 1. Start PostgreSQL

```bash
docker compose up -d postgres
```

#### 2. Run the Backend (`backend/`)

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

#### 3. Run the Frontend (`frontend/`)

```bash
cd frontend
npm install
npm start
```

#### 4. Run the Internal Console (`streamlit/`)

```bash
cd streamlit
pip install -r requirements.txt
streamlit run app.py
```
