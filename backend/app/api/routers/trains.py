from __future__ import annotations

from datetime import date
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, select
from sqlalchemy.orm import Session, aliased, selectinload

from app.db.deps import get_db
from app.models.schedule import Schedule
from app.models.train import Train
from app.schemas.trains import ScheduleStopPublic, TrainPublic, TrainSearchResult
from app.services.booking import RouteInfo, seat_availability_for_route

router = APIRouter(prefix="/trains", tags=["trains"])


@router.get("", response_model=list[TrainPublic])
def list_trains(db: Session = Depends(get_db)) -> list[TrainPublic]:
    trains = db.execute(select(Train).order_by(Train.train_no.asc())).scalars().all()
    return [
        TrainPublic(
            train_no=t.train_no,
            name=t.name,
            src_station_id=t.src_station_id,
            dest_station_id=t.dest_station_id,
            total_seats=t.total_seats,
            week_days=[getattr(v, "value", str(v)) for v in t.week_days],
        )
        for t in trains
    ]


@router.get("/search", response_model=list[TrainSearchResult])
def search_trains(
    *,
    src_station_id: int = Query(..., description="Source station_id"),
    dest_station_id: int = Query(..., description="Destination station_id"),
    journey_date: date = Query(..., alias="date", description="Journey date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
) -> list[TrainSearchResult]:
    s_src = aliased(Schedule)
    s_dest = aliased(Schedule)

    rows = db.execute(
        select(Train, s_src, s_dest)
        .join(
            s_src,
            and_(
                s_src.train_no == Train.train_no,
                s_src.curr_station_id == src_station_id,
            ),
        )
        .join(
            s_dest,
            and_(
                s_dest.train_no == Train.train_no,
                s_dest.curr_station_id == dest_station_id,
            ),
        )
        .where(s_src.stop_index < s_dest.stop_index)
        .order_by(Train.train_no.asc())
    ).all()

    results: list[TrainSearchResult] = []
    for train, src_stop, dest_stop in rows:
        # Validate run instance using the same rule as booking.
        start_date = journey_date - timedelta(days=int(src_stop.dep_day) - 1)
        start_weekday = start_date.strftime("%A")
        week_days = [getattr(v, "value", str(v)) for v in train.week_days]
        if start_weekday not in week_days:
            continue

        fare = int((dest_stop.fare - src_stop.fare).to_integral_value())
        if fare <= 0:
            continue

        route = RouteInfo(
            train=train,
            src_stop=src_stop,
            dest_stop=dest_stop,
            start_date=start_date,
            src_index=int(src_stop.stop_index),
            dest_index=int(dest_stop.stop_index),
            fare=fare,
        )

        results.append(
            TrainSearchResult(
                train=TrainPublic(
                    train_no=train.train_no,
                    name=train.name,
                    src_station_id=train.src_station_id,
                    dest_station_id=train.dest_station_id,
                    total_seats=train.total_seats,
                    week_days=week_days,
                ),
                src_station_id=src_station_id,
                dest_station_id=dest_station_id,
                journey_date=journey_date,
                availability=seat_availability_for_route(db, route=route),
            )
        )

    return results


@router.get("/{train_no}/schedule", response_model=list[ScheduleStopPublic])
def get_train_schedule(train_no: int, db: Session = Depends(get_db)) -> list[ScheduleStopPublic]:
    train = db.get(Train, train_no)
    if train is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Train not found")

    stops = (
        db.execute(
            select(Schedule)
            .where(Schedule.train_no == train_no)
            .order_by(Schedule.stop_index.asc())
            .options(selectinload(Schedule.current_station), selectinload(Schedule.next_station))
        )
        .scalars()
        .all()
    )

    if not stops:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Schedule not found for train",
        )

    return [
        ScheduleStopPublic(
            sch_id=s.sch_id,
            train_no=s.train_no,
            curr_station_id=s.curr_station_id,
            curr_station_name=s.current_station.name if s.current_station else str(s.curr_station_id),
            next_station_id=s.next_station_id,
            next_station_name=(s.next_station.name if s.next_station is not None else None),
            arr_day=s.arr_day,
            arr_time=s.arr_time,
            dep_day=s.dep_day,
            dep_time=s.dep_time,
            stop_index=s.stop_index,
            fare=s.fare,
            delay_time=str(s.delay_time),
        )
        for s in stops
    ]

