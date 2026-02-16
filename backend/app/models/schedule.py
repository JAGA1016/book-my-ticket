from __future__ import annotations

from datetime import time
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    Numeric,
    Time,
    UniqueConstraint,
)
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.railway_station import RailwayStation
    from app.models.train import Train


class Schedule(Base):
    __tablename__ = "schedule"
    __table_args__ = (
        # Ensures departure is not before arrival (normalized fields).
        CheckConstraint(
            "(arr_day < dep_day) OR (arr_day = dep_day AND arr_time <= dep_time)",
            name="schedule_arr_before_dep",
        ),
        CheckConstraint("fare >= 0", name="schedule_fare_nonnegative"),
        CheckConstraint("delay_time >= INTERVAL '0'", name="schedule_delay_nonnegative"),
        UniqueConstraint("train_no", "stop_index", name="schedule_train_stop_index_unique"),
    )

    sch_id: Mapped[int] = mapped_column(primary_key=True)

    train_no: Mapped[int] = mapped_column(
        ForeignKey("train.train_no", ondelete="CASCADE"),
        nullable=False,
    )
    curr_station_id: Mapped[int] = mapped_column(
        ForeignKey("railway_station.station_id", ondelete="CASCADE"),
        nullable=False,
    )
    next_station_id: Mapped[int | None] = mapped_column(
        ForeignKey("railway_station.station_id", ondelete="CASCADE"),
        nullable=True,
    )

    # Normalized schedule time (replaces DAY_TIME_Format composite usage in application code).
    arr_day: Mapped[int] = mapped_column(Integer, nullable=False)
    arr_time: Mapped[time] = mapped_column(Time, nullable=False)
    dep_day: Mapped[int] = mapped_column(Integer, nullable=False)
    dep_time: Mapped[time] = mapped_column(Time, nullable=False)

    stop_index: Mapped[int] = mapped_column(Integer, nullable=False)

    fare: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False)
    delay_time: Mapped[object] = mapped_column(
        pg.INTERVAL,
        nullable=False,
    )

    train: Mapped["Train"] = relationship("Train", back_populates="schedules")
    current_station: Mapped["RailwayStation"] = relationship(
        "RailwayStation",
        back_populates="schedules_as_current",
        foreign_keys=[curr_station_id],
    )
    next_station: Mapped["RailwayStation | None"] = relationship(
        "RailwayStation",
        back_populates="schedules_as_next",
        foreign_keys=[next_station_id],
    )

