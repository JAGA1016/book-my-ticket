from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Iterable

from fastapi import HTTPException, status
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, aliased

from app.models.enums import SeatType, TicketStatus
from app.models.passenger import Passenger
from app.models.schedule import Schedule
from app.models.seat import Seat
from app.models.ticket import Ticket
from app.models.train import Train


@dataclass(frozen=True)
class RouteInfo:
    train: Train
    src_stop: Schedule
    dest_stop: Schedule
    start_date: date  # calendar date when the train starts at its source station
    src_index: int
    dest_index: int
    fare: int


def _weekday_name(d: date) -> str:
    # Matches Days enum values ("Monday", ...).
    return d.strftime("%A")


def _as_weekday_strings(values: Iterable[object]) -> list[str]:
    out: list[str] = []
    for v in values:
        if isinstance(v, str):
            out.append(v)
        else:
            # SQLAlchemy Postgres ENUM may materialize as Python Enum instances.
            # Use `.value` when available so we get "Monday" not "Days.Monday".
            out.append(getattr(v, "value", str(v)))
    return out


def get_route_info(
    db: Session,
    *,
    train_no: int,
    src_station_id: int,
    dest_station_id: int,
    journey_date: date,
) -> RouteInfo:
    train = db.get(Train, train_no)
    if train is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Train not found")

    src_stop = db.execute(
        select(Schedule).where(
            and_(
                Schedule.train_no == train_no,
                Schedule.curr_station_id == src_station_id,
            )
        )
    ).scalar_one_or_none()
    if src_stop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source station not found in train schedule",
        )

    dest_stop = db.execute(
        select(Schedule).where(
            and_(
                Schedule.train_no == train_no,
                Schedule.curr_station_id == dest_station_id,
            )
        )
    ).scalar_one_or_none()
    if dest_stop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Destination station not found in train schedule",
        )

    if src_stop.stop_index >= dest_stop.stop_index:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid route: destination must be after source in the schedule",
        )

    # Train "start date" for this run instance, derived from boarding station dep_day.
    # dep_day is 1-based day-of-journey.
    start_date = journey_date - timedelta(days=int(src_stop.dep_day) - 1)
    start_weekday = _weekday_name(start_date)
    if start_weekday not in _as_weekday_strings(train.week_days):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Train does not run for the requested date",
        )

    # Fare between src and dest: schedule.fare is cumulative from train source to curr station.
    fare_dec = Decimal(dest_stop.fare) - Decimal(src_stop.fare)
    # Ticket.cost is INT in schema; fares are effectively integer-valued in seed data.
    fare = int(fare_dec.to_integral_value())
    if fare <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid fare for the requested route",
        )

    return RouteInfo(
        train=train,
        src_stop=src_stop,
        dest_stop=dest_stop,
        start_date=start_date,
        src_index=int(src_stop.stop_index),
        dest_index=int(dest_stop.stop_index),
        fare=fare,
    )


def _overlaps(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    # Segments are half-open: [start, end). Overlap exists if max(starts) < min(ends).
    return max(a_start, b_start) < min(a_end, b_end)


def _seat_type_lock_id(seat_type: SeatType) -> int:
    # Stable mapping used to disambiguate seat types in advisory locks.
    if seat_type == SeatType.AC:
        return 1
    if seat_type == SeatType.NON_AC:
        return 2
    return abs(hash(seat_type.value)) % 10_000


def _acquire_allocation_lock(
    db: Session,
    *,
    train_no: int,
    start_date: date,
    seat_type: SeatType,
) -> None:
    """
    Serialize seat allocation within a (train run, seat_type) scope.

    We use a transaction-scoped Postgres advisory lock so concurrent requests
    cannot double-assign the same seat.
    """

    key1 = int(train_no)
    key2 = int(start_date.toordinal()) * 10 + _seat_type_lock_id(seat_type)
    # Consume the result to ensure the statement is fully executed.
    db.execute(select(func.pg_advisory_xact_lock(key1, key2))).scalar_one_or_none()


def _confirmed_ticket_segments_for_run(
    db: Session,
    *,
    train_no: int,
    seat_type: SeatType,
    start_date: date,
) -> list[tuple[int, int, int]]:
    """
    Returns list of (seat_id, src_index, dest_index) for confirmed tickets
    that belong to the specified train run (same derived start_date).
    """

    s_src = aliased(Schedule)
    s_dest = aliased(Schedule)

    rows = db.execute(
        select(
            Ticket.seat_id,
            Ticket.journey_date,
            s_src.dep_day,
            s_src.stop_index,
            s_dest.stop_index,
        )
        .join(
            s_src,
            and_(
                s_src.train_no == Ticket.train_no,
                s_src.curr_station_id == Ticket.src_station_id,
            ),
        )
        .join(
            s_dest,
            and_(
                s_dest.train_no == Ticket.train_no,
                s_dest.curr_station_id == Ticket.dest_station_id,
            ),
        )
        .where(
            and_(
                Ticket.train_no == train_no,
                Ticket.booking_status == TicketStatus.Confirmed.value,
                Ticket.seat_type == seat_type.value,
                Ticket.seat_id.is_not(None),
            )
        )
    ).all()

    segs: list[tuple[int, int, int]] = []
    for seat_id, t_date, dep_day, src_idx, dest_idx in rows:
        # Derive run instance start_date for the other ticket.
        other_start = t_date - timedelta(days=int(dep_day) - 1)
        if other_start != start_date:
            continue
        segs.append((int(seat_id), int(src_idx), int(dest_idx)))
    return segs


def find_available_seat(
    db: Session,
    *,
    train_no: int,
    seat_type: SeatType,
    start_date: date,
    src_index: int,
    dest_index: int,
) -> Seat | None:
    # Session is configured with autoflush=False; ensure any in-txn changes (e.g. a cancellation
    # clearing seat_id) are reflected in subsequent SELECTs.
    db.flush()

    seats = db.execute(
        select(Seat)
        .where(
            and_(
                Seat.train_no == train_no,
                Seat.seat_type == seat_type.value,
            )
        )
        .order_by(Seat.seat_no.asc().nullslast())
        # Lock candidate seats while we decide to avoid concurrent double-assignment.
        .with_for_update()
    ).scalars().all()
    if not seats:
        return None

    confirmed_segments = _confirmed_ticket_segments_for_run(
        db,
        train_no=train_no,
        seat_type=seat_type,
        start_date=start_date,
    )

    blocked: set[int] = set()
    for seat_id, other_src, other_dest in confirmed_segments:
        if _overlaps(src_index, dest_index, other_src, other_dest):
            blocked.add(seat_id)

    for seat in seats:
        if int(seat.seat_id) not in blocked:
            return seat
    return None


def try_allocate_seat_for_ticket(
    db: Session,
    *,
    ticket: Ticket,
    route: RouteInfo,
    seat_type: SeatType,
) -> None:
    _acquire_allocation_lock(
        db,
        train_no=int(route.train.train_no),
        start_date=route.start_date,
        seat_type=seat_type,
    )

    seat = find_available_seat(
        db,
        train_no=route.train.train_no,
        seat_type=seat_type,
        start_date=route.start_date,
        src_index=route.src_index,
        dest_index=route.dest_index,
    )
    if seat is None:
        ticket.booking_status = TicketStatus.Waiting.value
        ticket.seat_id = None
        ticket.seat_type = seat_type.value
        return

    ticket.booking_status = TicketStatus.Confirmed.value
    ticket.seat_id = int(seat.seat_id)
    ticket.seat_type = seat_type.value


def reallocate_waiting_tickets_for_run(
    db: Session,
    *,
    train_no: int,
    start_date: date,
) -> int:
    """
    Attempts seat allocation for waiting tickets on a given train run (same derived start_date),
    in booking_time order. Returns number of tickets newly confirmed.
    """

    # Session has autoflush=False; ensure cancellations / seat releases in this transaction are
    # flushed before we compute availability for the waiting queue.
    db.flush()

    s_src = aliased(Schedule)

    waiting_rows = db.execute(
        select(Ticket)
        .join(
            s_src,
            and_(
                s_src.train_no == Ticket.train_no,
                s_src.curr_station_id == Ticket.src_station_id,
            ),
        )
        .where(
            and_(
                Ticket.train_no == train_no,
                Ticket.booking_status == TicketStatus.Waiting.value,
                # Filter to same run instance:
                (Ticket.journey_date - (s_src.dep_day - 1)) == start_date,
            )
        )
        .order_by(Ticket.booking_time.asc())
        .with_for_update()
    ).scalars().all()

    confirmed = 0
    for t in waiting_rows:
        # ticket.seat_type is required for allocation; enforce.
        if not t.seat_type:
            continue

        route = get_route_info(
            db,
            train_no=int(t.train_no),
            src_station_id=int(t.src_station_id),
            dest_station_id=int(t.dest_station_id),
            journey_date=t.journey_date,
        )

        before = t.booking_status
        try_allocate_seat_for_ticket(
            db,
            ticket=t,
            route=route,
            seat_type=SeatType(t.seat_type),
        )
        if before != TicketStatus.Confirmed.value and t.booking_status == TicketStatus.Confirmed.value:
            confirmed += 1

        db.flush()

    return confirmed


def create_booking(
    db: Session,
    *,
    user_id: int,
    train_no: int,
    src_station_id: int,
    dest_station_id: int,
    journey_date: date,
    passengers: list[tuple[str, int, SeatType]],
) -> list[Ticket]:
    if not passengers:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No passengers provided")

    route = get_route_info(
        db,
        train_no=train_no,
        src_station_id=src_station_id,
        dest_station_id=dest_station_id,
        journey_date=journey_date,
    )

    created: list[Ticket] = []

    # Transaction boundary is managed by the caller; we just operate on this Session.
    for name, age, seat_type in passengers:
        p = Passenger(name=name, age=age)
        db.add(p)
        db.flush()  # get pid

        t = Ticket(
            cost=route.fare,
            src_station_id=src_station_id,
            dest_station_id=dest_station_id,
            train_no=train_no,
            user_id=user_id,
            journey_date=journey_date,
            pid=p.pid,
            seat_type=seat_type.value,
        )
        db.add(t)
        db.flush()  # get pnr

        try_allocate_seat_for_ticket(db, ticket=t, route=route, seat_type=seat_type)
        db.flush()

        created.append(t)

    return created


def seat_availability_for_route(
    db: Session,
    *,
    route: RouteInfo,
) -> dict[str, int]:
    """
    Returns available seat counts for each SeatType for the given route and run instance.
    """

    totals = dict(
        db.execute(
            select(Seat.seat_type, func.count(Seat.seat_id))
            .where(Seat.train_no == route.train.train_no)
            .group_by(Seat.seat_type)
        ).all()
    )

    out: dict[str, int] = {}
    for st in SeatType:
        total = int(totals.get(st.value, 0))
        if total == 0:
            out[st.value] = 0
            continue

        segs = _confirmed_ticket_segments_for_run(
            db,
            train_no=route.train.train_no,
            seat_type=st,
            start_date=route.start_date,
        )
        blocked: set[int] = set()
        for seat_id, other_src, other_dest in segs:
            if _overlaps(route.src_index, route.dest_index, other_src, other_dest):
                blocked.add(seat_id)

        out[st.value] = max(total - len(blocked), 0)

    return out

