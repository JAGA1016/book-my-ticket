"""
SQLAlchemy ORM models.

Importing this package should register all mapped classes on the shared Base metadata.
"""

from app.models.enums import (  # noqa: F401
    DAYS_ENUM,
    DML_TYPE_ENUM,
    SEAT_TYPE_ENUM,
    TICKET_STATUS_ENUM,
    Days,
    DmlType,
    SeatType,
    TicketStatus,
)
from app.models.passenger import Passenger  # noqa: F401
from app.models.railway_manager import RailwayManager  # noqa: F401
from app.models.railway_station import RailwayStation  # noqa: F401
from app.models.schedule import Schedule  # noqa: F401
from app.models.seat import Seat  # noqa: F401
from app.models.ticket import Ticket  # noqa: F401
from app.models.train import Train  # noqa: F401
from app.models.updated_stations_schedule import UpdatedStationsSchedule  # noqa: F401
from app.models.user import User  # noqa: F401

