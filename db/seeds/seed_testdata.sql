-- Test data for BookMyTicket domain APIs (stations/trains/schedules/seats).
--
-- Prereq:
-- - Your DB schema from `db/schema/*.sql` is applied
-- - Alembic migration `0002_normalize_schedule_times_add_stop_index` is applied
--   (so schedule has: arr_day, arr_time, dep_day, dep_time, stop_index)
--
-- Safe to re-run: uses UPSERTs for idempotency.

BEGIN;

-- 1) Stations
INSERT INTO railway_station (name, city, state)
VALUES
  ('Alpha Junction', 'Alpha City', 'TestState'),
  ('Beta Central',   'Beta City',  'TestState'),
  ('Gamma Town',     'Gamma City', 'TestState'),
  ('Delta Terminal', 'Delta City', 'TestState')
ON CONFLICT (name) DO UPDATE
SET city  = EXCLUDED.city,
    state = EXCLUDED.state;

-- 2) Trains (run on all days to simplify testing)
INSERT INTO train (name, src_station_id, dest_station_id, total_seats, week_days)
VALUES
  (
    'InterCity Express',
    (SELECT station_id FROM railway_station WHERE name = 'Alpha Junction'),
    (SELECT station_id FROM railway_station WHERE name = 'Delta Terminal'),
    4,
    ARRAY['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']::days[]
  ),
  (
    'Coastal Runner',
    (SELECT station_id FROM railway_station WHERE name = 'Alpha Junction'),
    (SELECT station_id FROM railway_station WHERE name = 'Gamma Town'),
    2,
    ARRAY['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']::days[]
  )
ON CONFLICT (name) DO UPDATE
SET src_station_id = EXCLUDED.src_station_id,
    dest_station_id = EXCLUDED.dest_station_id,
    total_seats = EXCLUDED.total_seats,
    week_days = EXCLUDED.week_days;

-- 3) Schedules (normalized fields; migration trigger should populate composite columns if present)
-- InterCity Express route: Alpha -> Beta -> Gamma -> Delta
INSERT INTO schedule (
  train_no, curr_station_id, next_station_id,
  arr_day, arr_time, dep_day, dep_time,
  stop_index, fare, delay_time
)
VALUES
  (
    (SELECT train_no FROM train WHERE name = 'InterCity Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Alpha Junction'),
    (SELECT station_id FROM railway_station WHERE name = 'Beta Central'),
    1, TIME '08:00', 1, TIME '08:10',
    0, 0.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'InterCity Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Beta Central'),
    (SELECT station_id FROM railway_station WHERE name = 'Gamma Town'),
    1, TIME '10:00', 1, TIME '10:05',
    1, 100.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'InterCity Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Gamma Town'),
    (SELECT station_id FROM railway_station WHERE name = 'Delta Terminal'),
    1, TIME '12:00', 1, TIME '12:05',
    2, 180.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'InterCity Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Delta Terminal'),
    NULL,
    1, TIME '14:00', 1, TIME '14:00',
    3, 300.00, INTERVAL '0 minutes'
  )
ON CONFLICT (train_no, stop_index) DO UPDATE
SET curr_station_id = EXCLUDED.curr_station_id,
    next_station_id = EXCLUDED.next_station_id,
    arr_day = EXCLUDED.arr_day,
    arr_time = EXCLUDED.arr_time,
    dep_day = EXCLUDED.dep_day,
    dep_time = EXCLUDED.dep_time,
    fare = EXCLUDED.fare,
    delay_time = EXCLUDED.delay_time;

-- Coastal Runner route: Alpha -> Beta -> Gamma
INSERT INTO schedule (
  train_no, curr_station_id, next_station_id,
  arr_day, arr_time, dep_day, dep_time,
  stop_index, fare, delay_time
)
VALUES
  (
    (SELECT train_no FROM train WHERE name = 'Coastal Runner'),
    (SELECT station_id FROM railway_station WHERE name = 'Alpha Junction'),
    (SELECT station_id FROM railway_station WHERE name = 'Beta Central'),
    1, TIME '09:00', 1, TIME '09:10',
    0, 0.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Coastal Runner'),
    (SELECT station_id FROM railway_station WHERE name = 'Beta Central'),
    (SELECT station_id FROM railway_station WHERE name = 'Gamma Town'),
    1, TIME '11:00', 1, TIME '11:05',
    1, 120.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Coastal Runner'),
    (SELECT station_id FROM railway_station WHERE name = 'Gamma Town'),
    NULL,
    1, TIME '13:00', 1, TIME '13:00',
    2, 220.00, INTERVAL '0 minutes'
  )
ON CONFLICT (train_no, stop_index) DO UPDATE
SET curr_station_id = EXCLUDED.curr_station_id,
    next_station_id = EXCLUDED.next_station_id,
    arr_day = EXCLUDED.arr_day,
    arr_time = EXCLUDED.arr_time,
    dep_day = EXCLUDED.dep_day,
    dep_time = EXCLUDED.dep_time,
    fare = EXCLUDED.fare,
    delay_time = EXCLUDED.delay_time;

-- 4) Seats
-- InterCity Express: 2 AC seats + 2 NON-AC seats
INSERT INTO seat (seat_no, train_no, seat_type)
VALUES
  (1, (SELECT train_no FROM train WHERE name = 'InterCity Express'), 'AC'),
  (2, (SELECT train_no FROM train WHERE name = 'InterCity Express'), 'AC'),
  (3, (SELECT train_no FROM train WHERE name = 'InterCity Express'), 'NON-AC'),
  (4, (SELECT train_no FROM train WHERE name = 'InterCity Express'), 'NON-AC')
ON CONFLICT (seat_no, train_no) DO UPDATE
SET seat_type = EXCLUDED.seat_type;

-- Coastal Runner: 1 AC seat + 1 NON-AC seat
INSERT INTO seat (seat_no, train_no, seat_type)
VALUES
  (1, (SELECT train_no FROM train WHERE name = 'Coastal Runner'), 'AC'),
  (2, (SELECT train_no FROM train WHERE name = 'Coastal Runner'), 'NON-AC')
ON CONFLICT (seat_no, train_no) DO UPDATE
SET seat_type = EXCLUDED.seat_type;

COMMIT;

