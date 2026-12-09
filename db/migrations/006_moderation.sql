-- Moderation: why someone says "not garbage", reviewer decisions on cleanups, and a 'removed' spot status.
-- Run in the Neon SQL editor. The API keeps working if this has not been run yet (the new features just stay off).
ALTER TABLE spot_signals ADD COLUMN IF NOT EXISTS reason TEXT CHECK (reason IN ('not_waste','already_cleaned','wrong_place','other'));
ALTER TABLE cleanups ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;
ALTER TABLE cleanups ADD COLUMN IF NOT EXISTS reviewer_note TEXT CHECK (char_length(reviewer_note) <= 300);
ALTER TABLE spots DROP CONSTRAINT IF EXISTS spots_status_check;
ALTER TABLE spots ADD CONSTRAINT spots_status_check CHECK (status IN ('open','cleaned','disputed','removed'));
CREATE INDEX IF NOT EXISTS cleanups_pending_ix ON cleanups (created_at) WHERE verdict = 'pending_review';
