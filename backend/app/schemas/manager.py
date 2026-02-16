from __future__ import annotations

from datetime import time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


DayName = Literal[
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


class DayTimeInput(BaseModel):
    day: int = Field(..., ge=1, le=7, description="Day of journey (1..7)")
    time: time


class SeatInput(BaseModel):
    seat_no: int = Field(..., gt=0)
    seat_type: str = Field(..., description="Seat type (e.g. 'AC' or 'NON-AC')")


class ManagerCreateScheduleRequest(BaseModel):
    train_name: str = Field(..., min_length=1, max_length=100)
    week_days: list[DayName] = Field(..., min_length=1)

    station_ids: list[int] = Field(..., min_length=2, description="Ordered list of station_ids")
    arrivals: list[DayTimeInput] = Field(..., min_length=2)
    departures: list[DayTimeInput] = Field(..., min_length=2)
    fares: list[Decimal] = Field(..., min_length=2, description="Cumulative fare at each stop")

    seats: list[SeatInput] = Field(..., min_length=1)

    overwrite_existing: bool = Field(
        default=False,
        description="If true and train_name exists, replaces its schedules and seats.",
    )


class ManagerDelayUpdateRequest(BaseModel):
    delay_minutes: int = Field(..., ge=0, description="Delay in minutes (>= 0)")

