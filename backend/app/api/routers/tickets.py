from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import Principal, get_current_principal, require_user
from app.db.deps import get_db
from app.models.enums import SeatType, TicketStatus
from app.models.ticket import Ticket
from app.schemas.tickets import (
    BookTicketsRequest,
    BookTicketsResponse,
    CancelTicketResponse,
    SeatPublic,
    TicketPublic,
)
from app.services.booking import (
    create_booking,
    get_route_info,
    reallocate_waiting_tickets_for_run,
)

router = APIRouter(prefix="/tickets", tags=["tickets"])


def _parse_seat_type(value: str) -> SeatType:
    raw = value.strip()
    normalized = raw.replace("_", "-")
    if normalized.upper() == "AC":
        return SeatType.AC
    if normalized.upper() in {"NON-AC", "NONAC"}:
        return SeatType.NON_AC
    return SeatType(normalized)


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


@router.post(
    "/book",
    response_model=BookTicketsResponse,
    status_code=status.HTTP_201_CREATED,
)
def book_tickets(
    payload: BookTicketsRequest,
    principal: Principal = Depends(require_user),
    db: Session = Depends(get_db),
) -> BookTicketsResponse:
    passengers: list[tuple[str, int, SeatType]] = []
    for p in payload.passengers:
        try:
            st = _parse_seat_type(p.seat_type)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid seat_type: {p.seat_type}",
            )
        passengers.append((p.name, p.age, st))

    try:
        created = create_booking(
            db,
            user_id=int(principal.user.user_id),  # type: ignore[union-attr]
            train_no=payload.train_no,
            src_station_id=payload.src_station_id,
            dest_station_id=payload.dest_station_id,
            journey_date=payload.journey_date,
            passengers=passengers,
        )
        pnrs = [t.pnr for t in created]
        db.commit()
    except Exception:
        db.rollback()
        raise

    tickets = (
        db.execute(
            select(Ticket)
            .where(Ticket.pnr.in_(pnrs))
            .options(
                selectinload(Ticket.passenger),
                selectinload(Ticket.seat),
                selectinload(Ticket.src_station),
                selectinload(Ticket.dest_station),
            )
            .order_by(Ticket.pnr.asc())
        )
        .scalars()
        .all()
    )

    return BookTicketsResponse(tickets=[_ticket_to_public(t) for t in tickets])


@router.get("/pnr/{pnr}", response_model=TicketPublic)
def ticket_by_pnr(
    pnr: int,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> TicketPublic:
    t = (
        db.execute(
            select(Ticket)
            .where(Ticket.pnr == pnr)
            .options(
                selectinload(Ticket.passenger),
                selectinload(Ticket.seat),
                selectinload(Ticket.src_station),
                selectinload(Ticket.dest_station),
            )
        )
        .scalar_one_or_none()
    )
    if t is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    if principal.role == "user" and principal.user is not None:
        if int(t.user_id) != int(principal.user.user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    return _ticket_to_public(t)


@router.post("/{pnr}/cancel", response_model=CancelTicketResponse)
def cancel_ticket(
    pnr: int,
    principal: Principal = Depends(require_user),
    db: Session = Depends(get_db),
) -> CancelTicketResponse:
    user_id = int(principal.user.user_id)  # type: ignore[union-attr]

    try:
        t = (
            db.execute(select(Ticket).where(Ticket.pnr == pnr).with_for_update())
            .scalar_one_or_none()
        )
        if t is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
        if int(t.user_id) != user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
        if t.booking_status == TicketStatus.Cancelled.value:
            return CancelTicketResponse(pnr=t.pnr, status=TicketStatus.Cancelled.value)

        # Cancel the ticket.
        t.booking_status = TicketStatus.Cancelled.value
        t.seat_id = None
        # Session is configured with autoflush=False; flush so reallocation sees the freed seat.
        db.flush()

        # Reallocate waiting tickets for the same train run.
        route = get_route_info(
            db,
            train_no=int(t.train_no),
            src_station_id=int(t.src_station_id),
            dest_station_id=int(t.dest_station_id),
            journey_date=t.journey_date,
        )
        reallocate_waiting_tickets_for_run(db, train_no=int(t.train_no), start_date=route.start_date)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return CancelTicketResponse(pnr=pnr, status=TicketStatus.Cancelled.value)

