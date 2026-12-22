# C02 architecture, authentication and schema

## Profile boundary

C02 reuses C01 PostgreSQL, RabbitMQ, Document/outbox relay and Worker. Its Compose override replaces only the published Gateway command with the C02 authenticated app. The existing anonymous C01 Gateway is not running in that profile. Internal C01 Document/Worker have no host-published HTTP ports. PostgreSQL and RabbitMQ diagnostic ports bind to loopback. The default compose.yaml intentionally remains the original anonymous local C01 profile; it must not be presented as the C02 security boundary.

~~~mermaid
flowchart LR
 Browser[API client] --> C02[C02 authenticated Gateway]
 C02 -->|session and live membership| DB[(PostgreSQL)]
 C02 -->|atomic job + owner + outbox| DB
 Relay[C01 Document relay] -->|due outbox read| DB
 Relay -->|persistent confirmed publish| MQ[RabbitMQ]
 MQ --> Worker[C01 Worker]
 Worker -->|unique result + attempts| DB
 C02 -->|validated code / JWKS| IdP[Google or isolated test IdP]
~~~

## Local authentication and authorization

~~~mermaid
sequenceDiagram
 participant U as Client
 participant A as C02 Gateway
 participant P as PostgreSQL
 U->>A: Login email + password
 A->>A: Verify salted scrypt hash
 A->>P: Check lock/throttle; insert session token hash
 A-->>U: Opaque token (one hour)
 U->>A: Bearer token + tenant/resource request
 A->>P: Session hash, expiry, revocation, unlocked user
 A->>P: Tenant lock + live membership + RBAC + debt
 A->>P: Tenant-constrained resource action + audit
 P-->>A: COMMIT
 A-->>U: Success or generic denial
~~~

No plaintext password is stored. scrypt N=131072,r=8,p=1 uses a fresh 16-byte salt and 64-byte derived key; verification uses timingSafeEqual. Opaque session and invitation secrets use 32 random bytes and only their SHA-256 digests are persisted. Passwords are limited to 12–128 characters; login failure responses are generic. Request body/query/headers are not logged by C02. Audit stores safe identity/action metadata, never password/session/invitation secrets. Shared C01 logging remains unchanged.

## OIDC browser-bound flow

~~~mermaid
sequenceDiagram
 participant U as Browser
 participant A as C02 Gateway
 participant I as Identity provider
 participant P as PostgreSQL
 U->>A: Start login or authenticated explicit link
 A->>P: State digest + browser digest + nonce + PKCE verifier + mode/session
 A-->>U: Authorization URL and HttpOnly SameSite=Lax transaction cookie
 U->>I: Authorization Code request, state, nonce, S256 challenge
 I-->>U: Redirect code + state
 U->>A: Callback with browser cookie
 A->>P: Atomically consume unexpired transaction once
 A->>I: Exchange code + verifier
 I-->>A: Signed ID token
 A->>A: openid-client validates state/nonce/signature/issuer/audience/expiry
 A->>P: Explicit link: same live local session + unique issuer/subject
 A->>P: Login: existing issuer/subject only; never email-link
 A-->>U: Link confirmation or local session
~~~

The nonce and PKCE verifier are short-lived transaction secrets kept server-side until expiry. They are not logged or exported as evidence. Link callbacks can use the validated browser-bound transaction and captured live local session for browser navigation; an explicitly supplied Bearer header must match that same user/session. Callback consumes the transaction even if the token exchange fails. Google configuration requires HTTPS issuer and real client registration. Only the isolated mock profile enables HTTP for the allowlisted local provider host.

## Database ERD (additive migration 003)

~~~mermaid
erDiagram
 c02_users ||--o{ c02_sessions : has
 c02_users ||--o{ c02_memberships : joins
 c02_tenants ||--o{ c02_memberships : contains
 c02_tenants ||--o{ c02_documents : owns
 c02_users ||--o{ c02_documents : creates
 jobs ||--o| c02_documents : mapped_job
 c02_tenants ||--o{ c02_invitations : invites
 c02_users ||--o{ c02_external_identities : links
 c02_users ||--o{ c02_oidc_transactions : starts
 c02_sessions ||--o{ c02_oidc_transactions : binds
 c02_users ||--o{ c02_audit : actor
 c02_tenants ||--o{ c02_audit : scope
~~~

Membership primary key (tenant_id,user_id); external identity primary key (issuer,subject); unique normalized email and session/invitation token digest; FK-backed document/job mapping; role/state checks. Security mutations and their required allow audit are committed together. Denials are audited after rollback using trusted actor/validated tenant metadata. Audit append success depends on PostgreSQL availability; no independent external audit sink is claimed.

Migration runner applies 001, 002 and 003 under the original migration advisory lock. Applied C01 migrations are unchanged. Bring up the migrate service before updated apps; do not reset volumes. Seed fixtures refuse a non-empty identity database rather than overwrite user records. Exact starting fixture: Tenant A/Admin A/Member A and Tenant B/Admin B. Additional synthetic accounts created by negative tests do not create more tenants.
