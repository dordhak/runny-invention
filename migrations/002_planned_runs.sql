-- Planned runs: a start time, and a way to cancel a run without deleting it.
-- Safe to run again, and it never deletes or changes existing rows.

ALTER TABLE sessions ADD COLUMN IF NOT EXISTS start_time TIME; -- Malaysian time. Empty means check-in is open all day.
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS cancelled BOOLEAN NOT NULL DEFAULT FALSE;
