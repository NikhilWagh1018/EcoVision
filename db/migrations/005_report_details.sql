-- What the reporter says about the spot (guided report form). All optional so old clients keep working.
-- Run in the Neon SQL editor. The API keeps working if this has not been run yet; it just ignores the new fields.
ALTER TABLE reports ADD COLUMN IF NOT EXISTS severity_user  TEXT CHECK (severity_user IN ('small','medium','large','massive'));
ALTER TABLE reports ADD COLUMN IF NOT EXISTS waste_type     TEXT;
ALTER TABLE reports ADD COLUMN IF NOT EXISTS complaint_type TEXT;
ALTER TABLE reports ADD COLUMN IF NOT EXISTS landmark       TEXT CHECK (char_length(landmark) <= 120);
ALTER TABLE reports ADD COLUMN IF NOT EXISTS device_hash    TEXT;  -- for the daily limit; SHA-256, no raw id stored
CREATE INDEX IF NOT EXISTS reports_device_day_ix ON reports (device_hash, received_at);
