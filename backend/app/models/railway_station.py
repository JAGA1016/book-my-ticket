from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.schedule import Schedule
    from app.models.train import Train


class RailwayStation(Base):
    __tablename__ = "railway_station"

    station_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)

    # Relationships
    trains_from: Mapped[list["Train"]] = relationship(
        "Train",
        back_populates="src_station",
        foreign_keys="Train.src_station_id",
    )
    trains_to: Mapped[list["Train"]] = relationship(
        "Train",
        back_populates="dest_station",
        foreign_keys="Train.dest_station_id",
    )

    schedules_as_current: Mapped[list["Schedule"]] = relationship(
        "Schedule",
        back_populates="current_station",
        foreign_keys="Schedule.curr_station_id",
    )
    schedules_as_next: Mapped[list["Schedule"]] = relationship(
        "Schedule",
        back_populates="next_station",
        foreign_keys="Schedule.next_station_id",
    )

