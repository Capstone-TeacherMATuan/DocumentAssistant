BEGIN;
ALTER TABLE refunds ADD COLUMN IF NOT EXISTS sandbox_key text;
CREATE UNIQUE INDEX IF NOT EXISTS refunds_sandbox_key ON refunds(payment_id,sandbox_key) WHERE sandbox_key IS NOT NULL;
INSERT INTO schema_migrations(version) VALUES ('005_sandbox_refund') ON CONFLICT DO NOTHING;
COMMIT;
