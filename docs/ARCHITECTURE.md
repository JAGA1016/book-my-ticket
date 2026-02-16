## Architecture

### Overview

This repository is split into three top-level parts:

- `backend/`: FastAPI service (HTTP JSON API), SQLAlchemy ORM, JWT auth
- `frontend/streamlit_app/`: Streamlit UI that calls the backend over HTTP (no direct DB access)
- `db/`: schema + seed + maintenance SQL for local development

### Architecture diagram

```mermaid
flowchart LR
  subgraph Frontend["Frontend"]
    ST["Streamlit UI<br/>`frontend/streamlit_app/`"]
  end

  subgraph Backend["Backend"]
    API["FastAPI<br/>`backend/app/`"]
    AUTH["JWT auth<br/>`/auth/*`"]
    MGR["Manager APIs<br/>`/manager/*`"]
    TIX["Ticketing APIs<br/>`/tickets/*`"]
  end

  subgraph DB["Postgres"]
    CORE["Core tables<br/>stations / trains / schedule / seats / tickets / users / passengers"]
    AUDIT["Audit log table<br/>`updated_stations_schedule`"]
  end

  ST -->|"HTTP JSON"| API
  ST -->|"Bearer token"| AUTH
  API --> AUTH
  API --> MGR
  API --> TIX
  API -->|"SQLAlchemy ORM"| CORE
  MGR -->|"writes audit rows"| AUDIT
```

### Data flow

- Streamlit UI → FastAPI backend → Postgres
- Auth is handled in the backend via JWT. The UI stores the token in Streamlit session state and sends it as `Authorization: Bearer <token>`.

### Business logic ownership

- **Backend owns business rules** (booking, cancellation, seat allocation, schedule edits).
- DB-side triggers/procedures from the legacy implementation are considered **retired**. If they exist in a database, they should be removed using `db/maintenance/retire_db_logic.sql` to avoid double-allocation or side effects.

### Seat allocation & concurrency (high level)

- Allocation checks segment overlap using `schedule.stop_index` and confirmed tickets for the same train run instance.
- Allocation uses a Postgres transaction-scoped advisory lock to prevent concurrent double-assignment.

