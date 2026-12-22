CREATE TABLE c02_users (
 id uuid PRIMARY KEY, email text NOT NULL UNIQUE CHECK(email=lower(email)), password_hash text NOT NULL,
 locked boolean NOT NULL DEFAULT false, failures integer NOT NULL DEFAULT 0, login_blocked_until timestamptz,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE c02_tenants(id uuid PRIMARY KEY,name text NOT NULL,debt boolean NOT NULL DEFAULT false);
CREATE TABLE c02_memberships(tenant_id uuid NOT NULL REFERENCES c02_tenants(id),user_id uuid NOT NULL REFERENCES c02_users(id),
 role text NOT NULL CHECK(role IN ('admin','member','viewer')),active boolean NOT NULL DEFAULT true,PRIMARY KEY(tenant_id,user_id));
CREATE TABLE c02_sessions(id uuid PRIMARY KEY,user_id uuid NOT NULL REFERENCES c02_users(id),token_hash text NOT NULL UNIQUE,
 expires_at timestamptz NOT NULL,revoked boolean NOT NULL DEFAULT false,created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE c02_invitations(id uuid PRIMARY KEY,tenant_id uuid NOT NULL REFERENCES c02_tenants(id),email text NOT NULL,
 role text NOT NULL CHECK(role IN ('member','viewer')),token_hash text NOT NULL UNIQUE,expires_at timestamptz NOT NULL,
 revoked boolean NOT NULL DEFAULT false,accepted_by uuid REFERENCES c02_users(id),created_by uuid NOT NULL REFERENCES c02_users(id));
CREATE TABLE c02_external_identities(issuer text NOT NULL,subject text NOT NULL,user_id uuid NOT NULL REFERENCES c02_users(id),PRIMARY KEY(issuer,subject));
CREATE TABLE c02_oidc_transactions(state_hash text PRIMARY KEY,browser_hash text NOT NULL,nonce text NOT NULL,verifier text NOT NULL,
 user_id uuid REFERENCES c02_users(id),session_id uuid REFERENCES c02_sessions(id),mode text NOT NULL CHECK(mode IN ('login','link')),
 expires_at timestamptz NOT NULL,used boolean NOT NULL DEFAULT false);
CREATE TABLE c02_documents(id uuid PRIMARY KEY,tenant_id uuid NOT NULL REFERENCES c02_tenants(id),owner_id uuid NOT NULL REFERENCES c02_users(id),
 job_id uuid NOT NULL UNIQUE REFERENCES jobs(id),name text NOT NULL,deleted boolean NOT NULL DEFAULT false);
CREATE INDEX c02_documents_tenant ON c02_documents(tenant_id);
CREATE TABLE c02_audit(id bigserial PRIMARY KEY,actor_id uuid REFERENCES c02_users(id),tenant_id uuid REFERENCES c02_tenants(id),
 action text NOT NULL,target text,outcome text NOT NULL CHECK(outcome IN ('allow','deny')),correlation_id text NOT NULL,created_at timestamptz NOT NULL DEFAULT now());
