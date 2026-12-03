ALTER TABLE receipt_extractions
    ADD COLUMN IF NOT EXISTS receipt_breakdown JSONB NOT NULL DEFAULT '[]'::jsonb;
