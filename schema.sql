-- Run this once in Neon's SQL Editor. It is safe to run again: existing tables are left alone.

CREATE TABLE IF NOT EXISTS runners (
  id            INTEGER GENERATED ALWAYS AS IDENTITY UNIQUE, -- keeps the order people joined in
  tp_id         TEXT PRIMARY KEY
                CHECK (tp_id <> '' AND tp_id = lower(replace(btrim(tp_id), ' ', ''))),
  name          TEXT NOT NULL,
  pace_choice   TEXT NOT NULL DEFAULT 'Slow',
  distance      INTEGER NOT NULL DEFAULT 0,
  total_km      INTEGER NOT NULL DEFAULT 0, -- stored, because some old km have no dates to add up
  session_count INTEGER NOT NULL DEFAULT 0,
  pacer         BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS sessions (
  id             INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  session_number INTEGER NOT NULL UNIQUE,
  date           DATE NOT NULL UNIQUE,
  location       TEXT NOT NULL,
  lat            DOUBLE PRECISION,
  lng            DOUBLE PRECISION,
  geofence_m     INTEGER NOT NULL DEFAULT 200
);

-- One row per runner per day: attendance and run status together
CREATE TABLE IF NOT EXISTS session_attendees (
  id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tp_id         TEXT NOT NULL REFERENCES runners (tp_id),
  run_date      DATE NOT NULL,
  session_id    INTEGER REFERENCES sessions (id), -- empty if they aren't on that day's attendance list
  status        TEXT NOT NULL DEFAULT 'verified'
                CHECK (status IN ('pending', 'pending_review', 'verified', 'rejected')),
  distance      INTEGER,
  check_in_time TIMESTAMPTZ, -- empty for dates from before run validation
  check_in_m    INTEGER,
  finish_time   TIMESTAMPTZ,
  finish_m      INTEGER,
  flags         TEXT[] NOT NULL DEFAULT '{}',
  verified_time TIMESTAMPTZ,
  verified_by   TEXT,
  UNIQUE (tp_id, run_date),
  UNIQUE (session_id, tp_id)
);
