from __future__ import annotations

import enum

from sqlalchemy.dialects import postgresql as pg


class Days(str, enum.Enum):
    Monday = "Monday"
    Tuesday = "Tuesday"
    Wednesday = "Wednesday"
    Thursday = "Thursday"
    Friday = "Friday"
    Saturday = "Saturday"
    Sunday = "Sunday"


class SeatType(str, enum.Enum):
    AC = "AC"
    NON_AC = "NON-AC"


class TicketStatus(str, enum.Enum):
    Waiting = "Waiting"
    Confirmed = "Confirmed"
    Cancelled = "Cancelled"


class DmlType(str, enum.Enum):
    INSERT = "INSERT"
    UPDATE = "UPDATE"
    DELETE = "DELETE"


# Postgres enum types.
#
# IMPORTANT:
# - The original schema defines these types unquoted (e.g. CREATE TYPE DAYS ...),
#   so Postgres stores them as lowercase names (days, seat_type, ticket_status, dml_type).
# - We set create_type=False because migrations (or existing DB bootstrap SQL) own creation.
def _enum_values(enum_cls: type[enum.Enum]) -> list[str]:
    # Persist/parse DB enum labels using Enum .value (not the member name).
    return [str(e.value) for e in enum_cls]  # type: ignore[misc]


DAYS_ENUM = pg.ENUM(Days, name="days", create_type=False, values_callable=_enum_values)
SEAT_TYPE_ENUM = pg.ENUM(SeatType, name="seat_type", create_type=False, values_callable=_enum_values)
TICKET_STATUS_ENUM = pg.ENUM(
    TicketStatus, name="ticket_status", create_type=False, values_callable=_enum_values
)
DML_TYPE_ENUM = pg.ENUM(DmlType, name="dml_type", create_type=False, values_callable=_enum_values)

