from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import String
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import DML_TYPE_ENUM


class UpdatedStationsSchedule(Base):
    __tablename__ = "updated_stations_schedule"

    sch_id: Mapped[int] = mapped_column(pg.BIGINT, primary_key=True)
    modified_type: Mapped[str] = mapped_column(DML_TYPE_ENUM, primary_key=True)
    modified_timestamp: Mapped[datetime] = mapped_column(primary_key=True)

    old_data: Mapped[dict[str, Any] | None] = mapped_column(pg.JSONB, nullable=True)
    new_data: Mapped[dict[str, Any] | None] = mapped_column(pg.JSONB, nullable=True)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)

