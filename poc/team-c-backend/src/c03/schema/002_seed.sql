-- C03 synthetic seed fixtures. Safe for Git: no real people, orgs or credentials.
-- Plans are config/seed fixtures (FR2-D09-09 admin config is exercised in tests
-- through the fixture admin operation, not a full admin console).
BEGIN;

INSERT INTO plans (code, name, tier, price_minor, currency, duration_days, seat_limit, storage_limit_bytes, features, ai_limits, restricted_features)
VALUES
  ('base_standard',    'Base Standard',    'base',     199000,  'VND', 30,  3,  524288000,
   '{"documents": true}'::jsonb,
   '{"summarize": 20, "extract": 5}'::jsonb,
   '{}'::jsonb),
  ('base_plus',        'Base Plus',        'base',     399000,  'VND', 30,  8,  2147483648,
   '{"documents": true}'::jsonb,
   '{"summarize": 60, "extract": 20}'::jsonb,
   '{}'::jsonb),
  ('extended_pro',     'Extended Pro',     'extended', 899000,  'VND', 30,  20, 10737418240,
   '{"documents": true}'::jsonb,
   '{"summarize": 200, "extract": 80}'::jsonb,
   '{"audit_export": true, "api_access": true}'::jsonb),
  ('extended_business','Extended Business','extended', 1590000, 'VND', 30,  40, 21474836480,
   '{"documents": true}'::jsonb,
   '{"summarize": 500, "extract": 200}'::jsonb,
   '{"audit_export": true, "api_access": true, "sso": true}'::jsonb)
ON CONFLICT (code) DO NOTHING;

INSERT INTO offers (code, plan_code, discount_minor, valid_from, valid_until, description)
VALUES
  ('launch_extended_10', 'extended_pro', 100000, '2026-12-01T00:00:00Z', '2027-01-01T00:00:00Z',
   'Synthetic launch offer: 100,000 VND off Extended Pro first purchase')
ON CONFLICT (code) DO NOTHING;

-- Demo fixture orgs/actors (C02 substitute identity). Tests create their own.
INSERT INTO app_orgs (id, name) VALUES
  ('org_demo_creditor', 'Demo Creditor Co (synthetic)'),
  ('org_demo_debtor',   'Demo Debtor Co (synthetic)'),
  ('org_demo_other',    'Demo Unrelated Co (synthetic)')
ON CONFLICT (id) DO NOTHING;

INSERT INTO app_actors (id, org_id, role, is_org_admin, display_name) VALUES
  ('act_demo_creditor_owner', 'org_demo_creditor', 'owner',        true,  'Demo Creditor Owner'),
  ('act_demo_creditor_member','org_demo_creditor', 'member',       false, 'Demo Creditor Member'),
  ('act_demo_debtor_user',    'org_demo_debtor',   'debtor_user',  false, 'Demo Debtor User'),
  ('act_demo_other_admin',    'org_demo_other',    'admin',        true,  'Demo Other Admin')
ON CONFLICT (id) DO NOTHING;

COMMIT;
