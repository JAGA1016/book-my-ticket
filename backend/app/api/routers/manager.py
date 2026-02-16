from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import Principal, require_manager
from app.db.deps import get_db
from app.models.enums import Days, DmlType, SeatType
from app.models.railway_station import RailwayStation
from app.models.schedule import Schedule
from app.models.seat import Seat
from app.models.train import Train
from app.models.updated_stations_schedule import UpdatedStationsSchedule
from app.schemas.manager import ManagerCreateScheduleRequest, ManagerDelayUpdateRequest
from app.schemas.stations import StationCreateRequest, StationPublic
from app.schemas.trains import ScheduleStopPublic, TrainPublic

router = APIRouter(prefix="/manager", tags=["manager"])


def _cmp_dt(day: int, t) -> tuple[int, object]:
    return (int(day), t)


def _schedule_to_public(s: Schedule) -> ScheduleStopPublic:
    return ScheduleStopPublic(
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


def _schedule_to_audit_payload(s: Schedule) -> dict:
    """
    JSON-serializable snapshot of a schedule row for audit logging.

    (JSONB cannot store Decimal/time/interval directly, so we stringify those fields.)
    """
    return {
        "sch_id": int(s.sch_id),
        "train_no": int(s.train_no),
        "curr_station_id": int(s.curr_station_id),
        "next_station_id": (int(s.next_station_id) if s.next_station_id is not None else None),
        "arr_day": int(s.arr_day),
        "arr_time": s.arr_time.isoformat(),
        "dep_day": int(s.dep_day),
        "dep_time": s.dep_time.isoformat(),
        "stop_index": int(s.stop_index),
        "fare": str(s.fare),
        "delay_time": str(s.delay_time),
    }


def _log_schedule_change(
    db: Session,
    *,
    sch_id: int,
    modified_type: DmlType,
    created_by: str,
    old_data: dict | None,
    new_data: dict | None,
) -> None:
    db.add(
        UpdatedStationsSchedule(
            sch_id=int(sch_id),
            modified_type=modified_type.value,
            modified_timestamp=datetime.utcnow(),
            created_by=created_by,
            old_data=old_data,
            new_data=new_data,
        )
    )


@router.post(
    "/stations",
    response_model=StationPublic,
    status_code=status.HTTP_201_CREATED,
)
def create_station(
    payload: StationCreateRequest,
    _: Principal = Depends(require_manager),
    db: Session = Depends(get_db),
) -> StationPublic:
    existing = db.execute(
        select(RailwayStation).where(RailwayStation.name == payload.name.strip())
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Station name already exists",
        )

    s = RailwayStation(name=payload.name.strip(), city=payload.city.strip(), state=payload.state.strip())
    db.add(s)
    db.commit()
    db.refresh(s)
    return StationPublic(station_id=s.station_id, name=s.name, city=s.city, state=s.state)


@router.post(
    "/schedules",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
)
def create_schedule(
    payload: ManagerCreateScheduleRequest,
    principal: Principal = Depends(require_manager),
    db: Session = Depends(get_db),
) -> dict:
    created_by = principal.manager.manager_username if principal.manager is not None else "unknown"

    # Basic shape validation
    n = len(payload.station_ids)
    if not (len(payload.arrivals) == len(payload.departures) == len(payload.fares) == n):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="station_ids/arrivals/departures/fares must have the same length",
        )

    if len(set(payload.station_ids)) != n:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="station_ids must be unique")

    # Time ordering + fare monotonicity checks (mirrors DB procedure intent)
    for i in range(n):
        arr = payload.arrivals[i]
        dep = payload.departures[i]
        if _cmp_dt(dep.day, dep.time) < _cmp_dt(arr.day, arr.time):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Departure cannot be before arrival at index {i}",
            )

        if payload.fares[i] < 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Fare cannot be negative")

        if i < n - 1:
            next_arr = payload.arrivals[i + 1]
            if _cmp_dt(dep.day, dep.time) >= _cmp_dt(next_arr.day, next_arr.time):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Departure at index {i} must be before next arrival at index {i+1}",
                )
            if payload.fares[i] >= payload.fares[i + 1]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Fare at index {i} must be less than fare at index {i+1}",
                )

    # Validate stations exist
    station_rows = db.execute(
        select(RailwayStation.station_id).where(RailwayStation.station_id.in_(payload.station_ids))
    ).all()
    if len(station_rows) != n:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="One or more station_ids not found")

    # Validate seats
    if len({s.seat_no for s in payload.seats}) != len(payload.seats):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Duplicate seat_no in seats")

    seat_models: list[Seat] = []
    for s in payload.seats:
        try:
            st = SeatType(s.seat_type.strip())
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid seat_type: {s.seat_type}")
        seat_models.append(Seat(seat_no=s.seat_no, seat_type=st.value, train_no=0))  # train_no set later

    train_name = payload.train_name.strip()
    week_days = [Days(d).value for d in payload.week_days]

    try:
        existing_train = db.execute(select(Train).where(Train.name == train_name)).scalar_one_or_none()
        if existing_train is not None and not payload.overwrite_existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Train already exists (set overwrite_existing=true to replace schedules/seats)",
            )

        # If overwriting, delete schedules/seats first (safe only when no tickets exist yet).
        if existing_train is not None:
            train = existing_train

            # Audit old schedule rows before deleting them (helps traceability when overwriting).
            old_stops = (
                db.execute(
                    select(Schedule)
                    .where(Schedule.train_no == train.train_no)
                    .order_by(Schedule.stop_index.asc())
                )
                .scalars()
                .all()
            )
            for stop in old_stops:
                _log_schedule_change(
                    db,
                    sch_id=int(stop.sch_id),
                    modified_type=DmlType.DELETE,
                    created_by=created_by,
                    old_data=_schedule_to_audit_payload(stop),
                    new_data=None,
                )

            db.execute(delete(Schedule).where(Schedule.train_no == train.train_no))
            db.execute(delete(Seat).where(Seat.train_no == train.train_no))
            train.src_station_id = payload.station_ids[0]
            train.dest_station_id = payload.station_ids[-1]
            train.total_seats = len(payload.seats)
            train.week_days = week_days
            db.add(train)
            db.flush()
        else:
            train = Train(
                name=train_name,
                src_station_id=payload.station_ids[0],
                dest_station_id=payload.station_ids[-1],
                total_seats=len(payload.seats),
                week_days=week_days,
            )
            db.add(train)
            db.flush()

        # Attach train_no to seat models and insert
        for sm in seat_models:
            sm.train_no = int(train.train_no)
            db.add(sm)

        # Insert schedule stops
        created_stops: list[Schedule] = []
        for i in range(n):
            curr_station_id = payload.station_ids[i]
            next_station_id = payload.station_ids[i + 1] if i < n - 1 else None
            arr = payload.arrivals[i]
            dep = payload.departures[i]
            fare: Decimal = payload.fares[i]

            stop = Schedule(
                train_no=int(train.train_no),
                curr_station_id=curr_station_id,
                next_station_id=next_station_id,
                arr_day=int(arr.day),
                arr_time=arr.time,
                dep_day=int(dep.day),
                dep_time=dep.time,
                stop_index=i,
                fare=fare,
                delay_time=timedelta(minutes=0),
            )
            db.add(stop)
            created_stops.append(stop)

        # Ensure sch_id values are assigned before audit inserts.
        db.flush()

        # Audit inserted schedule rows.
        for stop in created_stops:
            _log_schedule_change(
                db,
                sch_id=int(stop.sch_id),
                modified_type=DmlType.INSERT,
                created_by=created_by,
                old_data=None,
                new_data=_schedule_to_audit_payload(stop),
            )

        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    # Return created train + schedule (for immediate Swagger visibility)
    stops = (
        db.execute(
            select(Schedule)
            .where(Schedule.train_no == train.train_no)
            .order_by(Schedule.stop_index.asc())
            .options(selectinload(Schedule.current_station), selectinload(Schedule.next_station))
        )
        .scalars()
        .all()
    )

    return {
        "train": TrainPublic(
            train_no=train.train_no,
            name=train.name,
            src_station_id=train.src_station_id,
            dest_station_id=train.dest_station_id,
            total_seats=train.total_seats,
            week_days=[getattr(v, "value", str(v)) for v in train.week_days],
        ),
        "schedule": [_schedule_to_public(s) for s in stops],
    }


@router.patch("/schedules/{sch_id}/delay", response_model=ScheduleStopPublic)
def update_delay(
    sch_id: int,
    payload: ManagerDelayUpdateRequest,
    principal: Principal = Depends(require_manager),
    db: Session = Depends(get_db),
) -> ScheduleStopPublic:
    created_by = principal.manager.manager_username if principal.manager is not None else "unknown"

    s = (
        db.execute(
            select(Schedule)
            .where(Schedule.sch_id == sch_id)
            .options(selectinload(Schedule.current_station), selectinload(Schedule.next_station))
        )
        .scalar_one_or_none()
    )
    if s is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule stop not found")

    old_data = _schedule_to_audit_payload(s)

    try:
        s.delay_time = timedelta(minutes=int(payload.delay_minutes))
        db.add(s)
        db.flush()

        new_data = _schedule_to_audit_payload(s)
        _log_schedule_change(
            db,
            sch_id=int(s.sch_id),
            modified_type=DmlType.UPDATE,
            created_by=created_by,
            old_data=old_data,
            new_data=new_data,
        )

        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(s)
    return _schedule_to_public(s)

