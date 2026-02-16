"""Normalize schedule times and add stop_index.

- Renames composite columns:
  - schedule.arr_time -> schedule.arr_dt
  - schedule.dep_time -> schedule.dep_dt
- Adds normalized scalar columns:
  - arr_day INT, arr_time TIME, dep_day INT, dep_time TIME
- Adds stop_index INT (route order per train)

The composite columns are kept (as arr_dt/dep_dt) for compatibility with existing DB-side
functions/views during migration, while application code uses the normalized fields.
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0002_sched_norm_stopidx"
down_revision = "0001_baseline_existing_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1) Rename composite columns so we can reuse arr_time/dep_time names for TIME columns.
    op.alter_column("schedule", "arr_time", new_column_name="arr_dt")
    op.alter_column("schedule", "dep_time", new_column_name="dep_dt")

    # 2) Add normalized columns (nullable first; we backfill then enforce NOT NULL).
    op.add_column("schedule", sa.Column("arr_day", sa.Integer(), nullable=True))
    op.add_column("schedule", sa.Column("arr_time", sa.Time(), nullable=True))
    op.add_column("schedule", sa.Column("dep_day", sa.Integer(), nullable=True))
    op.add_column("schedule", sa.Column("dep_time", sa.Time(), nullable=True))
    op.add_column("schedule", sa.Column("stop_index", sa.Integer(), nullable=True))

    # 3) Keep normalized/composite representations in sync going forward.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION schedule_sync_times()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            -- Arrival (composite <-> scalar)
            IF NEW.arr_day IS NULL OR NEW.arr_time IS NULL THEN
                IF NEW.arr_dt IS NOT NULL THEN
                    NEW.arr_day := (NEW.arr_dt).day_of_journey;
                    NEW.arr_time := (NEW.arr_dt).time;
                END IF;
            END IF;

            IF NEW.arr_dt IS NULL AND NEW.arr_day IS NOT NULL AND NEW.arr_time IS NOT NULL THEN
                NEW.arr_dt := ROW(NEW.arr_day, NEW.arr_time)::day_time_format;
            END IF;

            -- Departure (composite <-> scalar)
            IF NEW.dep_day IS NULL OR NEW.dep_time IS NULL THEN
                IF NEW.dep_dt IS NOT NULL THEN
                    NEW.dep_day := (NEW.dep_dt).day_of_journey;
                    NEW.dep_time := (NEW.dep_dt).time;
                END IF;
            END IF;

            IF NEW.dep_dt IS NULL AND NEW.dep_day IS NOT NULL AND NEW.dep_time IS NOT NULL THEN
                NEW.dep_dt := ROW(NEW.dep_day, NEW.dep_time)::day_time_format;
            END IF;

            -- stop_index: if not provided, append to end for this train.
            IF NEW.stop_index IS NULL THEN
                SELECT COALESCE(MAX(stop_index), -1) + 1
                INTO NEW.stop_index
                FROM schedule
                WHERE train_no = NEW.train_no;
            END IF;

            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        """
        DROP TRIGGER IF EXISTS schedule_sync_times_trigger ON schedule;
        CREATE TRIGGER schedule_sync_times_trigger
        BEFORE INSERT OR UPDATE ON schedule
        FOR EACH ROW
        EXECUTE FUNCTION schedule_sync_times();
        """
    )

    # 4) Backfill normalized columns from composite columns for existing rows.
    op.execute(
        """
        UPDATE schedule
        SET
            arr_day = (arr_dt).day_of_journey,
            arr_time = (arr_dt).time,
            dep_day = (dep_dt).day_of_journey,
            dep_time = (dep_dt).time
        WHERE arr_day IS NULL
           OR arr_time IS NULL
           OR dep_day IS NULL
           OR dep_time IS NULL;
        """
    )

    # 5) Backfill stop_index using schedule order per train (by composite arrival datetime).
    op.execute(
        """
        WITH ordered AS (
            SELECT
                sch_id,
                row_number() OVER (
                    PARTITION BY train_no
                    ORDER BY (arr_dt).day_of_journey, (arr_dt).time, sch_id
                ) - 1 AS idx
            FROM schedule
        )
        UPDATE schedule AS s
        SET stop_index = o.idx
        FROM ordered AS o
        WHERE s.sch_id = o.sch_id
          AND s.stop_index IS NULL;
        """
    )

    # 6) Enforce NOT NULL and add constraints for the normalized representation.
    op.alter_column("schedule", "arr_day", nullable=False)
    op.alter_column("schedule", "arr_time", nullable=False)
    op.alter_column("schedule", "dep_day", nullable=False)
    op.alter_column("schedule", "dep_time", nullable=False)
    op.alter_column("schedule", "stop_index", nullable=False)

    op.create_check_constraint(
        "schedule_arr_before_dep",
        "schedule",
        "(arr_day < dep_day) OR (arr_day = dep_day AND arr_time <= dep_time)",
    )
    op.create_unique_constraint(
        "schedule_train_stop_index_unique",
        "schedule",
        ["train_no", "stop_index"],
    )


def downgrade() -> None:
    # Drop new constraints first.
    op.drop_constraint("schedule_train_stop_index_unique", "schedule", type_="unique")
    op.drop_constraint("schedule_arr_before_dep", "schedule", type_="check")

    # Drop sync trigger + function.
    op.execute("DROP TRIGGER IF EXISTS schedule_sync_times_trigger ON schedule;")
    op.execute("DROP FUNCTION IF EXISTS schedule_sync_times();")

    # Drop normalized columns.
    op.drop_column("schedule", "stop_index")
    op.drop_column("schedule", "dep_time")
    op.drop_column("schedule", "dep_day")
    op.drop_column("schedule", "arr_time")
    op.drop_column("schedule", "arr_day")

    # Rename composite columns back.
    op.alter_column("schedule", "dep_dt", new_column_name="dep_time")
    op.alter_column("schedule", "arr_dt", new_column_name="arr_time")

