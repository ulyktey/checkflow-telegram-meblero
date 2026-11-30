-- A reconstructed Telethon client needs the phone as well as the one-time
-- code and phone_code_hash to finish login. Keep it encrypted at rest.
ALTER TABLE telegram_login_challenges
    ADD COLUMN IF NOT EXISTS phone_encrypted BYTEA;
