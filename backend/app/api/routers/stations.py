from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.deps import get_db
from app.models.railway_station import RailwayStation
from app.schemas.stations import StationPublic

router = APIRouter(prefix="/stations", tags=["stations"])


@router.get("", response_model=list[StationPublic])
def list_stations(db: Session = Depends(get_db)) -> list[StationPublic]:
    stations = db.execute(select(RailwayStation).order_by(RailwayStation.name.asc())).scalars().all()
    return [
        StationPublic(
            station_id=s.station_id,
            name=s.name,
            city=s.city,
            state=s.state,
        )
        for s in stations
    ]

