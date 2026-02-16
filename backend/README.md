## Backend (FastAPI)

### Setup

- Create an env file:
  - Copy `backend/.env.example` to `backend/.env`
  - Set `DATABASE_URL` (no hardcoded credentials in code)

### Database schema/bootstrap

- Apply base schema SQL:
  - `db/schema/types.sql`
  - `db/schema/tables.sql`
- Then run Alembic migrations (at least `0002`), since the backend expects normalized `schedule` columns
  (`arr_day`, `arr_time`, `dep_day`, `dep_time`, `stop_index`).

### Install deps

From repo root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

### Run

From repo root:

```bash
uvicorn app.main:app --reload --app-dir backend
```

Then open `GET /health`.

