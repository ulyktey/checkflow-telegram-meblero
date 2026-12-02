-- Persist Telegram's permitted next delivery method and wait interval for login.
ALTER TABLE telegram_login_challenges
    ADD COLUMN IF NOT EXISTS next_delivery_method TEXT,
    ADD COLUMN IF NOT EXISTS resend_at TIMESTAMPTZ;
