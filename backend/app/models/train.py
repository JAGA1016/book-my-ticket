from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import DAYS_ENUM

if TYPE_CHECKING:
    from app.models.railway_station import RailwayStation
    from app.models.schedule import Schedule
    from app.models.seat import Seat
    from app.models.ticket import Ticket


class Train(Base):
    __tablename__ = "train"
    __table_args__ = (
        CheckConstraint("total_seats >= 0", name="train_total_seats_nonnegative"),
    )

    train_no: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    src_station_id: Mapped[int] = mapped_column(
        ForeignKey("railway_station.station_id", ondelete="CASCADE"),
        nullable=False,
    )
    dest_station_id: Mapped[int] = mapped_column(
        ForeignKey("railway_station.station_id", ondelete="CASCADE"),
        nullable=False,
    )

    total_seats: Mapped[int] = mapped_column(Integer, nullable=False)
    week_days: Mapped[list[str]] = mapped_column(pg.ARRAY(DAYS_ENUM), nullable=False)

    # Relationships
    src_station: Mapped["RailwayStation"] = relationship(
        "RailwayStation",
        back_populates="trains_from",
        foreign_keys=[src_station_id],
    )
    dest_station: Mapped["RailwayStation"] = relationship(
        "RailwayStation",
        back_populates="trains_to",
        foreign_keys=[dest_station_id],
    )

    seats: Mapped[list["Seat"]] = relationship("Seat", back_populates="train")
    schedules: Mapped[list["Schedule"]] = relationship("Schedule", back_populates="train")
    tickets: Mapped[list["Ticket"]] = relationship("Ticket", back_populates="train")

