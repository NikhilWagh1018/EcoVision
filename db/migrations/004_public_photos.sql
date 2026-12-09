-- Public URL of each photo when it is also hosted in a Supabase Storage bucket (see SUPABASE_* in .env.example).
ALTER TABLE photos ADD COLUMN IF NOT EXISTS public_url TEXT;
