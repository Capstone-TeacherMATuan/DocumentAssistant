BEGIN;
ALTER TABLE payments ADD COLUMN IF NOT EXISTS provider_merchant text;
ALTER TABLE payments ADD COLUMN IF NOT EXISTS gateway_url text;
INSERT INTO schema_migrations(version) VALUES ('004_sandbox') ON CONFLICT DO NOTHING;
COMMIT;
