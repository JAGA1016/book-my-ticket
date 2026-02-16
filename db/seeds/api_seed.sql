-- Seed data for testing FastAPI ORM endpoints (normalized schedule schema).
--
-- This replaces old procedure-based seeds in `main/tests/*.sql`:
-- - No `CALL add_schedule(...)` / `CALL book_tickets(...)`
-- - Inserts directly into tables with UPSERTs (idempotent)
--
-- Prereqs:
-- - Base schema from `db/schema/types.sql` + `db/schema/tables.sql` is applied
-- - Alembic migration `0002_normalize_schedule_times_add_stop_index` is applied
--   (so schedule has arr_day, arr_time, dep_day, dep_time, stop_index)
--
-- Run:
--   psql "$DATABASE_URL" -f db/seeds/api_seed.sql

BEGIN;

-- ---------------------------------------------------------------------------
-- Stations
-- ---------------------------------------------------------------------------
INSERT INTO railway_station (name, city, state)
VALUES
  ('Chennai_Central',        'Chennai',   'Tamil Nadu'),
  ('Secunderabad_Jn',        'Hyderabad', 'Telangana'),
  ('Bangalore_cantt',        'Bengaluru', 'Karnataka'),
  ('Vijayawada_jn',          'Vijayawada','Andhra Pradesh'),
  ('Palakkad_jn',            'Palakkad',  'Kerala'),
  ('Ernakulam',              'kochi',     'Kerala'),
  ('Ahmedabad_Jn',           'Ahmedabad', 'Gujarat'),
  ('Guwahati_Jn',            'Guwahati',  'Assam'),
  ('Howrah_Jn',              'Kolkata',   'West Bengal'),
  ('Kanpur_Central',         'Kanpur',    'Uttar Pradesh'),
  ('Hazrat_Nizamuddin',      'Delhi',     'Delhi'),
  ('Lucknow_Jn',             'Lucknow',   'Uttarakhand'),
  ('Mumbai_central',         'Mumbai',    'Maharashtra'),
  ('Jaipur_Jn',              'jaipur',    'Rajasthan')
ON CONFLICT (name) DO UPDATE
SET city = EXCLUDED.city,
    state = EXCLUDED.state;

-- ---------------------------------------------------------------------------
-- Trains + schedules + seats (derived from `main/tests/schedules.sql`)
-- ---------------------------------------------------------------------------

-- Helper note: all schedules use delay_time 0.

-- 1) Humsafar_Express: Bangalore_cantt -> Palakkad_jn -> Ernakulam
INSERT INTO train (name, src_station_id, dest_station_id, total_seats, week_days)
VALUES (
  'Humsafar_Express',
  (SELECT station_id FROM railway_station WHERE name = 'Bangalore_cantt'),
  (SELECT station_id FROM railway_station WHERE name = 'Ernakulam'),
  15,
  ARRAY['Monday','Wednesday','Friday']::days[]
)
ON CONFLICT (name) DO UPDATE
SET src_station_id = EXCLUDED.src_station_id,
    dest_station_id = EXCLUDED.dest_station_id,
    total_seats = EXCLUDED.total_seats,
    week_days = EXCLUDED.week_days;

INSERT INTO schedule (
  train_no, curr_station_id, next_station_id,
  arr_day, arr_time, dep_day, dep_time,
  stop_index, fare, delay_time
)
VALUES
  (
    (SELECT train_no FROM train WHERE name = 'Humsafar_Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Bangalore_cantt'),
    (SELECT station_id FROM railway_station WHERE name = 'Palakkad_jn'),
    1, TIME '18:00:00', 1, TIME '18:20:00',
    0, 0.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Humsafar_Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Palakkad_jn'),
    (SELECT station_id FROM railway_station WHERE name = 'Ernakulam'),
    2, TIME '06:00:00', 2, TIME '06:20:00',
    1, 100.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Humsafar_Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Ernakulam'),
    NULL,
    2, TIME '09:30:00', 2, TIME '10:00:00',
    2, 200.00, INTERVAL '0 minutes'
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

INSERT INTO seat (seat_no, train_no, seat_type)
SELECT s.seat_no, t.train_no, s.seat_type::seat_type
FROM (VALUES
  (1,'AC'),(2,'AC'),(3,'AC'),(4,'AC'),(5,'AC'),(6,'AC'),
  (7,'NON-AC'),(8,'NON-AC'),(9,'NON-AC'),(10,'NON-AC'),(11,'NON-AC'),(12,'NON-AC'),(13,'NON-AC'),(14,'NON-AC'),(15,'NON-AC')
) AS s(seat_no, seat_type)
CROSS JOIN (SELECT train_no FROM train WHERE name = 'Humsafar_Express') AS t(train_no)
ON CONFLICT (seat_no, train_no) DO UPDATE
SET seat_type = EXCLUDED.seat_type;

-- 2) Sabari express: Secunderabad_Jn -> Vijayawada_jn -> Palakkad_jn -> Ernakulam
INSERT INTO train (name, src_station_id, dest_station_id, total_seats, week_days)
VALUES (
  'Sabari express',
  (SELECT station_id FROM railway_station WHERE name = 'Secunderabad_Jn'),
  (SELECT station_id FROM railway_station WHERE name = 'Ernakulam'),
  7,
  ARRAY['Monday','Wednesday','Friday']::days[]
)
ON CONFLICT (name) DO UPDATE
SET src_station_id = EXCLUDED.src_station_id,
    dest_station_id = EXCLUDED.dest_station_id,
    total_seats = EXCLUDED.total_seats,
    week_days = EXCLUDED.week_days;

INSERT INTO schedule (
  train_no, curr_station_id, next_station_id,
  arr_day, arr_time, dep_day, dep_time,
  stop_index, fare, delay_time
)
VALUES
  (
    (SELECT train_no FROM train WHERE name = 'Sabari express'),
    (SELECT station_id FROM railway_station WHERE name = 'Secunderabad_Jn'),
    (SELECT station_id FROM railway_station WHERE name = 'Vijayawada_jn'),
    1, TIME '12:15:00', 1, TIME '12:40:00',
    0, 0.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Sabari express'),
    (SELECT station_id FROM railway_station WHERE name = 'Vijayawada_jn'),
    (SELECT station_id FROM railway_station WHERE name = 'Palakkad_jn'),
    1, TIME '19:00:00', 1, TIME '19:20:00',
    1, 120.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Sabari express'),
    (SELECT station_id FROM railway_station WHERE name = 'Palakkad_jn'),
    (SELECT station_id FROM railway_station WHERE name = 'Ernakulam'),
    2, TIME '07:30:00', 2, TIME '07:50:00',
    2, 220.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Sabari express'),
    (SELECT station_id FROM railway_station WHERE name = 'Ernakulam'),
    NULL,
    2, TIME '10:30:00', 2, TIME '10:50:00',
    3, 400.00, INTERVAL '0 minutes'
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

INSERT INTO seat (seat_no, train_no, seat_type)
SELECT s.seat_no, t.train_no, s.seat_type::seat_type
FROM (VALUES
  (1,'AC'),(2,'AC'),
  (3,'NON-AC'),(4,'NON-AC'),(5,'NON-AC'),(6,'NON-AC'),(7,'NON-AC')
) AS s(seat_no, seat_type)
CROSS JOIN (SELECT train_no FROM train WHERE name = 'Sabari express') AS t(train_no)
ON CONFLICT (seat_no, train_no) DO UPDATE
SET seat_type = EXCLUDED.seat_type;

-- 3) dennai Express: Chennai_Central -> Bangalore_cantt -> Howrah_Jn -> Lucknow_Jn
INSERT INTO train (name, src_station_id, dest_station_id, total_seats, week_days)
VALUES (
  'dennai Express',
  (SELECT station_id FROM railway_station WHERE name = 'Chennai_Central'),
  (SELECT station_id FROM railway_station WHERE name = 'Lucknow_Jn'),
  10,
  ARRAY['Monday','Saturday']::days[]
)
ON CONFLICT (name) DO UPDATE
SET src_station_id = EXCLUDED.src_station_id,
    dest_station_id = EXCLUDED.dest_station_id,
    total_seats = EXCLUDED.total_seats,
    week_days = EXCLUDED.week_days;

INSERT INTO schedule (
  train_no, curr_station_id, next_station_id,
  arr_day, arr_time, dep_day, dep_time,
  stop_index, fare, delay_time
)
VALUES
  (
    (SELECT train_no FROM train WHERE name = 'dennai Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Chennai_Central'),
    (SELECT station_id FROM railway_station WHERE name = 'Bangalore_cantt'),
    1, TIME '07:00:00', 1, TIME '07:20:00',
    0, 0.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'dennai Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Bangalore_cantt'),
    (SELECT station_id FROM railway_station WHERE name = 'Howrah_Jn'),
    1, TIME '19:00:00', 1, TIME '19:20:00',
    1, 900.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'dennai Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Howrah_Jn'),
    (SELECT station_id FROM railway_station WHERE name = 'Lucknow_Jn'),
    2, TIME '08:00:00', 2, TIME '08:20:00',
    2, 2200.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'dennai Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Lucknow_Jn'),
    NULL,
    2, TIME '20:00:00', 2, TIME '20:20:00',
    3, 5000.00, INTERVAL '0 minutes'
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

INSERT INTO seat (seat_no, train_no, seat_type)
SELECT s.seat_no, t.train_no, s.seat_type::seat_type
FROM (VALUES
  (1,'AC'),(2,'AC'),(3,'AC'),(4,'AC'),
  (5,'NON-AC'),(6,'NON-AC'),(7,'NON-AC'),(8,'NON-AC'),(9,'NON-AC'),(10,'NON-AC')
) AS s(seat_no, seat_type)
CROSS JOIN (SELECT train_no FROM train WHERE name = 'dennai Express') AS t(train_no)
ON CONFLICT (seat_no, train_no) DO UPDATE
SET seat_type = EXCLUDED.seat_type;

-- 4) Rajadhani Express: Hazrat_Nizamuddin -> Secunderabad_Jn -> Chennai_Central
INSERT INTO train (name, src_station_id, dest_station_id, total_seats, week_days)
VALUES (
  'Rajadhani Express',
  (SELECT station_id FROM railway_station WHERE name = 'Hazrat_Nizamuddin'),
  (SELECT station_id FROM railway_station WHERE name = 'Chennai_Central'),
  16,
  ARRAY['Monday','Thursday']::days[]
)
ON CONFLICT (name) DO UPDATE
SET src_station_id = EXCLUDED.src_station_id,
    dest_station_id = EXCLUDED.dest_station_id,
    total_seats = EXCLUDED.total_seats,
    week_days = EXCLUDED.week_days;

INSERT INTO schedule (
  train_no, curr_station_id, next_station_id,
  arr_day, arr_time, dep_day, dep_time,
  stop_index, fare, delay_time
)
VALUES
  (
    (SELECT train_no FROM train WHERE name = 'Rajadhani Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Hazrat_Nizamuddin'),
    (SELECT station_id FROM railway_station WHERE name = 'Secunderabad_Jn'),
    1, TIME '09:00:00', 1, TIME '09:30:00',
    0, 0.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Rajadhani Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Secunderabad_Jn'),
    (SELECT station_id FROM railway_station WHERE name = 'Chennai_Central'),
    3, TIME '06:00:00', 3, TIME '07:00:00',
    1, 5500.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Rajadhani Express'),
    (SELECT station_id FROM railway_station WHERE name = 'Chennai_Central'),
    NULL,
    3, TIME '23:00:00', 3, TIME '23:10:00',
    2, 7500.00, INTERVAL '0 minutes'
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

INSERT INTO seat (seat_no, train_no, seat_type)
SELECT s.seat_no, t.train_no, 'AC'::seat_type
FROM (
  SELECT generate_series(1,16) AS seat_no
) AS s
CROSS JOIN (SELECT train_no FROM train WHERE name = 'Rajadhani Express') AS t(train_no)
ON CONFLICT (seat_no, train_no) DO UPDATE
SET seat_type = EXCLUDED.seat_type;

-- 5) Palakkad Super Fast: Palakkad_jn -> Ernakulam
INSERT INTO train (name, src_station_id, dest_station_id, total_seats, week_days)
VALUES (
  'Palakkad Super Fast',
  (SELECT station_id FROM railway_station WHERE name = 'Palakkad_jn'),
  (SELECT station_id FROM railway_station WHERE name = 'Ernakulam'),
  5,
  ARRAY['Monday','Tuesday','Wednesday','Friday','Saturday']::days[]
)
ON CONFLICT (name) DO UPDATE
SET src_station_id = EXCLUDED.src_station_id,
    dest_station_id = EXCLUDED.dest_station_id,
    total_seats = EXCLUDED.total_seats,
    week_days = EXCLUDED.week_days;

INSERT INTO schedule (
  train_no, curr_station_id, next_station_id,
  arr_day, arr_time, dep_day, dep_time,
  stop_index, fare, delay_time
)
VALUES
  (
    (SELECT train_no FROM train WHERE name = 'Palakkad Super Fast'),
    (SELECT station_id FROM railway_station WHERE name = 'Palakkad_jn'),
    (SELECT station_id FROM railway_station WHERE name = 'Ernakulam'),
    1, TIME '08:00:00', 1, TIME '08:10:00',
    0, 0.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Palakkad Super Fast'),
    (SELECT station_id FROM railway_station WHERE name = 'Ernakulam'),
    NULL,
    1, TIME '11:00:00', 1, TIME '11:20:00',
    1, 120.00, INTERVAL '0 minutes'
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

INSERT INTO seat (seat_no, train_no, seat_type)
SELECT s.seat_no, t.train_no, s.seat_type::seat_type
FROM (VALUES
  (1,'AC'),(2,'AC'),(3,'AC'),
  (4,'NON-AC'),(5,'NON-AC')
) AS s(seat_no, seat_type)
CROSS JOIN (SELECT train_no FROM train WHERE name = 'Palakkad Super Fast') AS t(train_no)
ON CONFLICT (seat_no, train_no) DO UPDATE
SET seat_type = EXCLUDED.seat_type;

-- 6) Intercity: Howrah_Jn -> Kanpur_Central -> Guwahati_Jn -> Lucknow_Jn
INSERT INTO train (name, src_station_id, dest_station_id, total_seats, week_days)
VALUES (
  'Intercity',
  (SELECT station_id FROM railway_station WHERE name = 'Howrah_Jn'),
  (SELECT station_id FROM railway_station WHERE name = 'Lucknow_Jn'),
  3,
  ARRAY['Tuesday','Thursday','Saturday']::days[]
)
ON CONFLICT (name) DO UPDATE
SET src_station_id = EXCLUDED.src_station_id,
    dest_station_id = EXCLUDED.dest_station_id,
    total_seats = EXCLUDED.total_seats,
    week_days = EXCLUDED.week_days;

INSERT INTO schedule (
  train_no, curr_station_id, next_station_id,
  arr_day, arr_time, dep_day, dep_time,
  stop_index, fare, delay_time
)
VALUES
  (
    (SELECT train_no FROM train WHERE name = 'Intercity'),
    (SELECT station_id FROM railway_station WHERE name = 'Howrah_Jn'),
    (SELECT station_id FROM railway_station WHERE name = 'Kanpur_Central'),
    1, TIME '04:00:00', 1, TIME '04:10:00',
    0, 0.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Intercity'),
    (SELECT station_id FROM railway_station WHERE name = 'Kanpur_Central'),
    (SELECT station_id FROM railway_station WHERE name = 'Guwahati_Jn'),
    1, TIME '19:00:00', 1, TIME '19:12:00',
    1, 220.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Intercity'),
    (SELECT station_id FROM railway_station WHERE name = 'Guwahati_Jn'),
    (SELECT station_id FROM railway_station WHERE name = 'Lucknow_Jn'),
    2, TIME '05:00:00', 2, TIME '05:05:00',
    2, 330.00, INTERVAL '0 minutes'
  ),
  (
    (SELECT train_no FROM train WHERE name = 'Intercity'),
    (SELECT station_id FROM railway_station WHERE name = 'Lucknow_Jn'),
    NULL,
    2, TIME '20:00:00', 2, TIME '20:34:00',
    3, 430.00, INTERVAL '0 minutes'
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

INSERT INTO seat (seat_no, train_no, seat_type)
SELECT s.seat_no, t.train_no, s.seat_type::seat_type
FROM (VALUES
  (1,'AC'),(2,'AC'),(3,'NON-AC')
) AS s(seat_no, seat_type)
CROSS JOIN (SELECT train_no FROM train WHERE name = 'Intercity') AS t(train_no)
ON CONFLICT (seat_no, train_no) DO UPDATE
SET seat_type = EXCLUDED.seat_type;

COMMIT;

