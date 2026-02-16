
# BookMyTicket

Monorepo layout:

- `backend/`: FastAPI + SQLAlchemy ORM + JWT auth
- `frontend/streamlit_app/`: Streamlit UI client (calls backend over HTTP)
- `db/`:
  - `db/schema/`: base schema SQL (`types.sql`, `tables.sql`)
  - `db/seeds/`: seed SQL (`api_seed.sql`, `seed_testdata.sql`)
  - `db/maintenance/`: maintenance SQL (`retire_db_logic.sql`)

### Run (local)

- Docs:
  - `docs/LOCAL_SETUP.md`
  - `docs/ARCHITECTURE.md`

- Scripts (optional convenience):
  - `./scripts/bootstrap_db.sh`
  - `./scripts/seed_db.sh`
  - `./scripts/run_backend.sh`
  - `./scripts/run_frontend.sh`

- **Backend**:

```bash
uvicorn app.main:app --reload --app-dir backend
```

- **Streamlit**:

```bash
streamlit run frontend/streamlit_app/main.py
```

Configure:
- `DATABASE_URL` in `backend/.env`
- optional `API_BASE_URL` for Streamlit (defaults to `http://localhost:8000`)

