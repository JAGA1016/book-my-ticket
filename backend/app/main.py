from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.routers.auth import router as auth_router
from app.api.routers.manager import router as manager_router
from app.api.routers.stations import router as stations_router
from app.api.routers.tickets import router as tickets_router
from app.api.routers.trains import router as trains_router
from app.api.routers.users import router as users_router
from app.core.config import settings
from app.db.deps import get_db


app = FastAPI(
    title=settings.api_title,
    version=settings.api_version,
)

app.include_router(auth_router)
app.include_router(stations_router)
app.include_router(trains_router)
app.include_router(tickets_router)
app.include_router(users_router)
app.include_router(manager_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/db/health")
def db_health(db: Session = Depends(get_db)) -> dict[str, str]:
    """
    Confirms the API can connect to the configured database.
    """

    db.execute(text("SELECT 1"))
    return {"status": "ok"}

