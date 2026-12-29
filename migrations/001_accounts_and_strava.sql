-- Google accounts, member profiles and Strava.
-- Run schema.sql first. This file is safe to run again, and it never deletes or changes existing rows.
-- Run it with migrate.py, or paste it into Neon's SQL Editor.

-- One row per Google account. The TP number is not here: it is the key of the runners table,
-- and a new account doesn't have one until onboarding is finished.
CREATE TABLE IF NOT EXISTS users (
  id                      INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  google_sub              TEXT NOT NULL UNIQUE, -- Google's permanent ID. Emails can change, this can't.
  email                   TEXT NOT NULL UNIQUE CHECK (email = lower(email)),
  display_name            TEXT NOT NULL CHECK (btrim(display_name) <> ''),
  default_pace_group      TEXT CHECK (default_pace_group IN ('Fast', 'Medium', 'Slow')),
  preferred_distance_km   INTEGER CHECK (preferred_distance_km BETWEEN 1 AND 5),
  weekly_goal_km          INTEGER CHECK (weekly_goal_km BETWEEN 1 AND 200),
  avatar_url              TEXT, -- the Google photo
  custom_avatar_path      TEXT, -- key of an uploaded photo, see services/avatar_storage.py
  phone                   TEXT, -- private: only the owner and admins
  emergency_contact_name  TEXT, -- private
  emergency_contact_phone TEXT, -- private
  role                    TEXT NOT NULL DEFAULT 'runner' CHECK (role IN ('runner', 'pacer', 'admin')),
  profile_completed       BOOLEAN NOT NULL DEFAULT FALSE,
  created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Links a runner to their account. Empty for runners added before accounts existed.
-- Check-ins reach the account through it: session_attendees.tp_id -> runners.user_id -> users.id
ALTER TABLE runners ADD COLUMN IF NOT EXISTS user_id INTEGER UNIQUE REFERENCES users (id);

-- Lets a mistyped TP number be corrected in runners. The runner's check-ins follow it.
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conrelid = 'session_attendees'::regclass AND contype = 'f'
      AND confrelid = 'runners'::regclass AND confupdtype = 'c'
  ) THEN
    ALTER TABLE session_attendees
      DROP CONSTRAINT IF EXISTS session_attendees_tp_id_fkey,
      ADD CONSTRAINT session_attendees_tp_id_fkey
        FOREIGN KEY (tp_id) REFERENCES runners (tp_id) ON UPDATE CASCADE;
  END IF;
END $$;

-- Uploaded photos, already shrunk to a few KB each
CREATE TABLE IF NOT EXISTS avatars (
  key          TEXT PRIMARY KEY,
  content_type TEXT NOT NULL,
  data         BYTEA NOT NULL,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS strava_connections (
  user_id                 INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
  strava_athlete_id       BIGINT NOT NULL,
  strava_connected        BOOLEAN NOT NULL DEFAULT TRUE, -- FALSE when Strava has refused our token: connect again
  strava_is_mock          BOOLEAN NOT NULL,
  strava_access_token     TEXT, -- encrypted in live mode, see services/strava_service.py
  strava_refresh_token    TEXT, -- encrypted in live mode
  strava_token_expires_at TIMESTAMPTZ,
  strava_scope            TEXT,
  strava_last_synced_at   TIMESTAMPTZ,
  UNIQUE (strava_athlete_id, strava_is_mock) -- one Strava account can't belong to two members
);

CREATE TABLE IF NOT EXISTS strava_activities (
  id                   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id              INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  external_activity_id TEXT NOT NULL, -- Strava's ID. Mock ones start with mock-
  name                 TEXT NOT NULL,
  sport_type           TEXT NOT NULL,
  distance_m           DOUBLE PRECISION NOT NULL,
  moving_time_s        INTEGER NOT NULL,
  elapsed_time_s       INTEGER NOT NULL,
  start_date           TIMESTAMPTZ NOT NULL,
  is_mock              BOOLEAN NOT NULL,
  raw_payload          JSONB NOT NULL DEFAULT '{}', -- never holds maps or coordinates
  matched_checkin_id   INTEGER REFERENCES session_attendees (id) ON DELETE SET NULL,
  UNIQUE (user_id, external_activity_id)
);
