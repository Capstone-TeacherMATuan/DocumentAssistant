# C02 API reference

Run commands from poc/team-c-backend. In the isolated C02 profile the API is http://localhost:48080; Swagger UI /docs/ and machine-readable OpenAPI /openapi.json document every C02 route. Authentication uses Authorization: Bearer <opaque session token>; never put a session in a query parameter. Tokens returned by registration/login are sensitive and must not be saved to evidence or committed.

| Method and path | Request / result |
|---|---|
| POST /api/auth/register | {email,password}; 201 {userId,token}; rejects role/tenant assignment |
| POST /api/auth/login | {email,password}; 200 {userId,token}; one-hour session |
| POST /api/auth/logout | Current session; 204; immediate revocation |
| GET /api/auth/me | Current identity and active memberships |
| GET /api/tenants/:tenantId/documents | Tenant document list |
| POST /api/tenants/:tenantId/documents/process | {name,text}, Idempotency-Key header; 202 {jobId,documentId} |
| GET /api/tenants/:tenantId/documents/:documentId | Read mapped document |
| PATCH /api/tenants/:tenantId/documents/:documentId | {name}; owner or tenant admin; 204 |
| DELETE /api/tenants/:tenantId/documents/:documentId | Soft-delete; owner or admin; 204 |
| GET /api/tenants/:tenantId/jobs/:jobId | Tenant-constrained status and attempts |
| GET /api/tenants/:tenantId/jobs/:jobId/result | Completed result; 409 while unavailable |
| GET /api/tenants/:tenantId/members | Admin membership list |
| PATCH /api/tenants/:tenantId/members/:userId | Admin {role:admin/member/viewer}; 204; preserve final admin |
| DELETE /api/tenants/:tenantId/members/:userId | Admin revoke membership and outstanding invitations for that tenant/user; 204 |
| POST /api/tenants/:tenantId/members/:userId/lock | Admin {locked:boolean}; limited account-lock scope; 204 |
| POST /api/tenants/:tenantId/invitations | Admin {email,role:member/viewer,expiresInSeconds?}; 201 {id,token}; default one day, 60 seconds–7 days |
| DELETE /api/tenants/:tenantId/invitations/:invitationId | Admin revoke; 204 |
| POST /api/invitations/accept | Authenticated {token}; matching normalized email; single use; 204 |
| GET /api/tenants/:tenantId/audit | Admin latest 200 safe audit records |
| POST /api/oidc/login | Starts browser-bound login; 200 {authorizationUrl} and transaction cookie |
| POST /api/oidc/link | Current local session starts explicit linking; same response shape |
| GET /api/oidc/callback?code=...&state=... | Browser cookie required; validated link or existing identity login |

JSON bodies are strict, so injected role, owner, tenant or unknown fields are rejected where a schema exists. Tenant/resource/session data is always revalidated against PostgreSQL. Normal local job payload remains the same C01 inline-text subset (without fault fields). Legacy /api/jobs and /api/documents/process return 404 in C02; they are still available only in the separate original C01 profile.

Errors return {error:{code,correlationId}} without stack traces, credentials or raw provider errors. Status classes: 400 malformed/invalid input or expired/replayed invitation/OIDC transaction; 401 missing/expired/revoked credentials or locked account; 402 simulated debt restriction; 403 role/membership denial; 404 tenant-constrained resource absent; 409 unique conflict/idempotency mismatch/last-admin constraint/explicit linking required; 503 dependency/provider configuration unavailable. Request correlation IDs are validated and propagated to C01 jobs and audit rows.

## Minimal setup

~~~powershell
npm ci
npm run build
docker compose -p documentassistant-c02-local -f compose.yaml -f experiments/C02/compose.c02.yaml up -d --build --wait
~~~

For exact seeded test reproduction use node experiments/C02/verification/run.mjs, which includes the controlled provider only in its new isolated project. Use a fresh C02_RUN_ID for another run. Never run the local demo and automated test profile simultaneously on the fixed C02 ports. Stop only your matching project with docker compose -p ... -f ... stop; preserve volumes.

Standalone fixtures: set an ephemeral C02_FIXTURE_PASSWORD of at least 16 characters in the environment, plus DATABASE_URL for that isolated database, then run node dist/src/c02/fixtures.js. The seed refuses non-empty identity data. Initial account emails are admin-a@example.test, member-a@example.test, admin-b@example.test. No password is present in the repository. Registration intentionally creates no tenant membership; an admin invitation is required.
