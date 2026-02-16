from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class PassengerInput(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., gt=0)
    seat_type: str = Field(..., description="Seat type (e.g. 'AC' or 'NON-AC')")


class BookTicketsRequest(BaseModel):
    train_no: int
    src_station_id: int
    dest_station_id: int
    journey_date: date
    passengers: list[PassengerInput] = Field(..., min_length=1)


class SeatPublic(BaseModel):
    seat_id: int
    seat_no: int | None
    seat_type: str


class TicketPublic(BaseModel):
    pnr: int
    cost: int
    booking_status: str
    booking_time: datetime
    journey_date: date

    train_no: int
    src_station_id: int
    src_station_name: str
    dest_station_id: int
    dest_station_name: str

    passenger_name: str
    passenger_age: int

    seat: SeatPublic | None = None


class BookTicketsResponse(BaseModel):
    tickets: list[TicketPublic]


class CancelTicketResponse(BaseModel):
    pnr: int
    status: str

