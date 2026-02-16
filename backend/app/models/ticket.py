from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import SEAT_TYPE_ENUM, TICKET_STATUS_ENUM

if TYPE_CHECKING:
    from app.models.passenger import Passenger
    from app.models.railway_station import RailwayStation
    from app.models.seat import Seat
    from app.models.train import Train
    from app.models.user import User


class Ticket(Base):
    __tablename__ = "ticket"
    __table_args__ = (
        CheckConstraint("cost > 0", name="ticket_cost_positive"),
        # Matches original schema intent: journey date cannot be in the past.
        # (Note: CURRENT_DATE is evaluated at insert/update time.)
        CheckConstraint('"date" - CURRENT_DATE >= 0', name="ticket_date_not_past"),
    )

    pnr: Mapped[int] = mapped_column(
        primary_key=True,
        server_default=text("nextval('serial')"),
    )

    cost: Mapped[int] = mapped_column(Integer, nullable=False)

    src_station_id: Mapped[int] = mapped_column(
        ForeignKey("railway_station.station_id", ondelete="CASCADE"),
        nullable=False,
    )
    dest_station_id: Mapped[int] = mapped_column(
        ForeignKey("railway_station.station_id", ondelete="CASCADE"),
        nullable=False,
    )

    train_no: Mapped[int] = mapped_column(
        ForeignKey("train.train_no", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
    )

    journey_date: Mapped[date] = mapped_column("date", Date, nullable=False)

    pid: Mapped[UUID] = mapped_column(
        ForeignKey("passenger.pid", ondelete="CASCADE"),
        nullable=False,
    )

    seat_id: Mapped[int | None] = mapped_column(
        ForeignKey("seat.seat_id", ondelete="CASCADE"),
        nullable=True,
        default=None,
    )

    seat_type: Mapped[str | None] = mapped_column(
        SEAT_TYPE_ENUM,
        nullable=True,
        default=None,
    )

    booking_status: Mapped[str] = mapped_column(
        TICKET_STATUS_ENUM,
        nullable=False,
        server_default=text("'Waiting'"),
    )
    booking_time: Mapped[datetime] = mapped_column(
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="tickets")
    passenger: Mapped["Passenger"] = relationship("Passenger", back_populates="tickets")
    train: Mapped["Train"] = relationship("Train", back_populates="tickets")
    seat: Mapped["Seat | None"] = relationship("Seat", back_populates="tickets")

    src_station: Mapped["RailwayStation"] = relationship(
        "RailwayStation",
        foreign_keys=[src_station_id],
    )
    dest_station: Mapped["RailwayStation"] = relationship(
        "RailwayStation",
        foreign_keys=[dest_station_id],
    )

