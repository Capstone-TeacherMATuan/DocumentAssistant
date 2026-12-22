BEGIN;

-- Older debts did not record a debtor actor. Leave those rows unassigned until
-- a trusted migration can establish the intended debtor.
ALTER TABLE debts ADD COLUMN IF NOT EXISTS debtor_actor_id text REFERENCES app_actors(id);
CREATE INDEX IF NOT EXISTS ix_debts_debtor_actor ON debts(debtor_actor_id, due_date);
INSERT INTO schema_migrations(version) VALUES ('003_debt_actor') ON CONFLICT DO NOTHING;

COMMIT;
