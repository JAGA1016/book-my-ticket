from __future__ import annotations

from datetime import date, time
from decimal import Decimal

from pydantic import BaseModel, Field


class TrainPublic(BaseModel):
    train_no: int
    name: str
    src_station_id: int
    dest_station_id: int
    total_seats: int
    week_days: list[str]


class TrainSearchResult(BaseModel):
    train: TrainPublic
    src_station_id: int
    dest_station_id: int
    journey_date: date
    availability: dict[str, int] = Field(
        default_factory=dict,
        description="Available seats per seat type for the requested segment",
    )


class ScheduleStopPublic(BaseModel):
    sch_id: int
    train_no: int

    curr_station_id: int
    curr_station_name: str
    next_station_id: int | None
    next_station_name: str | None

    arr_day: int
    arr_time: time
    dep_day: int
    dep_time: time
    stop_index: int

    fare: Decimal
    delay_time: str

