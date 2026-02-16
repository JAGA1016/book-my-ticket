from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import Principal, require_user
from app.db.deps import get_db
from app.models.ticket import Ticket
from app.schemas.tickets import SeatPublic, TicketPublic

router = APIRouter(prefix="/users", tags=["users"])


def _ticket_to_public(t: Ticket) -> TicketPublic:
    seat = None
    if t.seat is not None:
        seat = SeatPublic(seat_id=t.seat.seat_id, seat_no=t.seat.seat_no, seat_type=t.seat.seat_type)

    return TicketPublic(
        pnr=t.pnr,
        cost=t.cost,
        booking_status=t.booking_status,
        booking_time=t.booking_time,
        journey_date=t.journey_date,
        train_no=t.train_no,
        src_station_id=t.src_station_id,
        src_station_name=t.src_station.name if t.src_station is not None else str(t.src_station_id),
        dest_station_id=t.dest_station_id,
        dest_station_name=t.dest_station.name if t.dest_station is not None else str(t.dest_station_id),
        passenger_name=t.passenger.name if t.passenger is not None else "",
        passenger_age=t.passenger.age if t.passenger is not None else 0,
        seat=seat,
    )


@router.get("/me/bookings", response_model=list[TicketPublic])
def my_bookings(
    principal: Principal = Depends(require_user),
    db: Session = Depends(get_db),
) -> list[TicketPublic]:
    user_id = int(principal.user.user_id)  # type: ignore[union-attr]

    tickets = (
        db.execute(
            select(Ticket)
            .where(Ticket.user_id == user_id)
            .options(
                selectinload(Ticket.passenger),
                selectinload(Ticket.seat),
                selectinload(Ticket.src_station),
                selectinload(Ticket.dest_station),
            )
            .order_by(Ticket.booking_time.desc())
        )
        .scalars()
        .all()
    )

    return [_ticket_to_public(t) for t in tickets]

