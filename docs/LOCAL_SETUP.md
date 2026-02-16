## Local setup

### Prerequisites

- Python 3.11+ recommended
- Postgres 14+ recommended
- `psql` CLI available in your PATH

### 1) Backend env

- Copy `backend/.env.example` → `backend/.env`
- Set at least:
  - `DATABASE_URL`
  - `JWT_SECRET_KEY`

### 2) Create/apply base schema

Apply the schema SQL (this creates types/tables expected by the ORM):

```bash
psql "$DATABASE_URL" -f db/schema/types.sql
psql "$DATABASE_URL" -f db/schema/tables.sql
```

### 3) Run Alembic migrations

The backend expects normalized schedule columns (`arr_day`, `arr_time`, `dep_day`, `dep_time`, `stop_index`), which are added by migration `0002`.

```bash
alembic -c backend/alembic.ini upgrade head
```

### 4) Seed data (optional)

Choose one:

- Larger sample dataset:

```bash
psql "$DATABASE_URL" -f db/seeds/api_seed.sql
```

- Small deterministic dataset:

```bash
psql "$DATABASE_URL" -f db/seeds/seed_testdata.sql
```

### 5) Run services

- Backend:

```bash
uvicorn app.main:app --reload --app-dir backend
```

- Streamlit UI:

```bash
streamlit run frontend/streamlit_app/main.py
```

### Maintenance: retire legacy DB logic (optional)

If you ever applied old triggers/procedures to the same DB, remove them:

```bash
psql "$DATABASE_URL" -f db/maintenance/retire_db_logic.sql
```

