from __future__ import annotations

from pydantic import BaseModel, Field


class StationPublic(BaseModel):
    station_id: int
    name: str
    city: str
    state: str


class StationCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    city: str = Field(..., min_length=1, max_length=100)
    state: str = Field(..., min_length=1, max_length=100)

