from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import SEAT_TYPE_ENUM

if TYPE_CHECKING:
    from app.models.ticket import Ticket
    from app.models.train import Train


class Seat(Base):
    __tablename__ = "seat"
    __table_args__ = (
        CheckConstraint("seat_no > 0", name="seat_seat_no_positive"),
        UniqueConstraint("seat_no", "train_no", name="seat_seat_no_train_no_unique"),
    )

    seat_id: Mapped[int] = mapped_column(primary_key=True)
    seat_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    train_no: Mapped[int] = mapped_column(
        ForeignKey("train.train_no", ondelete="CASCADE"),
        nullable=False,
    )
    seat_type: Mapped[str] = mapped_column(SEAT_TYPE_ENUM, nullable=False)

    train: Mapped["Train"] = relationship("Train", back_populates="seats")
    tickets: Mapped[list["Ticket"]] = relationship("Ticket", back_populates="seat")

