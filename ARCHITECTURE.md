# Silo Architecture

## Project Layout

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
│       │   └── <context>/
│       │       ├── domain/      # Entities, Value Objects, Aggregates, Domain Events
│       │       ├── app/         # Use cases / command & query handlers (CQRS-ready)
│       │       ├── infra/       # SQLAlchemy models, repositories, LLM/tool adapters
│       │       └── api/         # FastAPI routers, DTOs, CopilotKit actions/tools
│       └── main.py              # Composes routers & CopilotKit endpoints
├── streamlit/                   # Streamlit internal console
│   ├── app.py                   # Entry point
│   └── pages/                   # Evals, prompt tests, event log / DB inspector
└── docker-compose.yml           # Full-stack Compose setup (Postgres, backend, frontend, streamlit)
```

## How DDD Maps to the Stack

- **Domain Layer (`domain/`)**: Pure Python + Pydantic (frozen models for Value Objects, regular models/dataclasses for Entities and Aggregates). Zero FastAPI, SQLAlchemy, or LLM imports so core business rules stay deterministic and trivially unit-testable.
- **Application Layer (`app/`)**: Orchestrates use cases and defines repository interfaces (`Protocol` or `ABC`) so infrastructure stays swappable. Clean boundary for separating Commands (writes) and Queries (reads).
- **Infrastructure Layer (`infra/`)**: Concrete Postgres/SQLAlchemy repositories, Alembic migrations (separate Postgres schemas per bounded context, e.g. `notes.items`), and external/LLM adapters.
- **API Layer (`api/`)**: Thin FastAPI routers validating HTTP input with Pydantic DTOs and delegating to application handlers. CopilotKit agent actions/tools also live here and invoke the same application handlers so AI actions obey domain rules.
- **Frontend (`frontend/`)**: Feature folders mirror backend contexts 1:1. CopilotKit connects at the feature boundary to expose context-specific actions and state.
- **Streamlit (`streamlit/`)**: Internal console reading directly from Postgres or calling FastAPI endpoints to inspect domain events, test prompts, and run evals without polluting the Angular app.

## 3 Rules to Keep Silo Clean

1. **Strict context boundaries**: Context A never imports directly from Context B's `infra/` or database tables. Cross-context communication goes through an in-process domain event bus or an application-layer contract.
2. **One Postgres schema per context**: Namespace tables per bounded context (`<context>.<table>`) to enforce separation at the database level on a single lightweight Postgres container.
3. **Start with one thin slice**: Don't pre-build empty contexts. Wire one vertical slice end-to-end from `domain/` to Angular + CopilotKit before adding the next context.
