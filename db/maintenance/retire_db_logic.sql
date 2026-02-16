-- Retire legacy DB-side business logic (procedures + triggers).
--
-- Why:
-- - The FastAPI backend now implements booking/cancellation/seat-allocation in Python.
-- - Keeping DB-side allocation triggers/procedures risks double-allocation and hard-to-debug side effects.
--
-- Usage:
-- - Connect to the target database (the one in `DATABASE_URL`), then run:
--     \i db/maintenance/retire_db_logic.sql
--
-- This script is safe to run multiple times (idempotent).
-- It intentionally DOES NOT drop tables/types/indexes (schema/bootstrap stays intact).

-- ---------------------------------------------------------------------------
-- Triggers
-- ---------------------------------------------------------------------------

-- Seat allocation trigger (legacy: calls `allocate_seat` on INSERT/Cancel UPDATE).
DROP TRIGGER IF EXISTS assign_seat ON ticket;
DROP FUNCTION IF EXISTS book_seat();

-- Manager audit log trigger (legacy).
DROP TRIGGER IF EXISTS schedule_log ON schedule;
DROP FUNCTION IF EXISTS log_manager_actions();

-- Email format validation trigger (legacy).
DROP TRIGGER IF EXISTS check_email_trigger ON users;
DROP FUNCTION IF EXISTS check_email();

-- ---------------------------------------------------------------------------
-- Procedures (write paths) - legacy entrypoints that the backend replaced.
-- ---------------------------------------------------------------------------

DROP PROCEDURE IF EXISTS book_tickets(
    character varying[],
    integer[],
    seat_type[],
    character varying,
    character varying,
    character varying,
    date
);

DROP PROCEDURE IF EXISTS cancel_booking(integer);

DROP PROCEDURE IF EXISTS allocate_seat(
    integer,
    character varying,
    character varying,
    character varying,
    date,
    seat_type
);

DROP PROCEDURE IF EXISTS add_user(
    character varying,
    character varying,
    character varying,
    integer,
    character varying
);

DROP PROCEDURE IF EXISTS add_railway_station(
    character varying,
    character varying,
    character varying
);

DROP PROCEDURE IF EXISTS add_schedule(
    character varying,
    integer[],
    seat_type[],
    days[],
    character varying[],
    day_time_format[],
    day_time_format[],
    numeric[]
);

DROP PROCEDURE IF EXISTS update_train_status(
    character varying,
    character varying,
    interval
);

