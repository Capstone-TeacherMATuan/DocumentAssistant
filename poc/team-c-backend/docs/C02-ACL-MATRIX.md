# C02 provisional ACL matrix

Owner: Phuc Hau. Reviewer: Công Lê Thành / Team A. Scope: independent C02 PoC; A03 permission-aware RAG, B04 offline conflicts and C03 subscription contracts were templates only when inspected. This matrix is a local design, not an official requirement specification.

Every tenant action requires a live, unrevoked, unexpired session, an unlocked account, and an active membership for the tenant path. Backend database state determines role. Client role/tenant/owner body fields are rejected or ignored as claims; resource queries always constrain tenant ownership.

| Action | Admin | Member | Viewer | Non-member / unauthenticated | Tenant in simulated debt |
|---|---|---|---|---|---|
| List/read tenant documents | Allow | Allow | Allow | Deny | Allow for existing members |
| Read tenant job/status/result | Allow | Allow | Allow | Deny | Allow for existing members |
| Submit a processing document | Allow | Allow | Deny | Deny | Deny 402 |
| Rename/soft-delete document | Any tenant document | Own documents only | Deny | Deny | Deny 402 |
| List tenant members | Allow | Deny | Deny | Deny | Allow admin read |
| Create invitation (member/viewer only) | Allow | Deny | Deny | Deny | Deny 402 |
| Revoke invitation | Allow | Deny | Deny | Deny | Allow security cleanup |
| Accept invitation | Matching authenticated account, any current role; no active existing membership | Same | Same | Must authenticate | Deny 402 |
| Change member role | Allow; cannot remove final active admin | Deny | Deny | Deny | Deny 402 |
| Revoke membership | Allow; cannot revoke final active admin | Deny | Deny | Deny | Allow security cleanup |
| Lock/unlock account | Only an active non-admin member whose sole active membership is this tenant; cannot lock self | Deny | Deny | Deny | Allow security cleanup |
| Read tenant audit | Allow | Deny | Deny | Deny | Allow |
| Link external identity | User explicitly starts linking in their current local session; callback rechecks that same live session | Same | Same | Deny | Not tenant-scoped |

## Resource policy

All tenant members may read all documents in their tenant; this PoC does not implement private per-document sharing grants. Members can modify only resources they own; admins can manage all within their tenant. Delete is a C02 soft-delete: it hides its document/job/result from C02 queries without deleting C01 job/results or altering in-flight work. Data retention is pending product policy.

C02 writes jobs, initial outbox, ownership mapping and acceptance event in one PostgreSQL transaction. Idempotency is namespaced as c02:<validated tenant UUID>:<SHA-256 of supplied key>, below the C01 128-character key limit. The same key with identical normalized data within one tenant returns the same job; changed data conflicts. Different tenants can use the same key independently. C02 job/result routes require a non-deleted tenant document mapping. They cannot expose C01 legacy jobs with no C02 ownership row.

## Live revocation and race boundary

Every request reads authoritative session/account and membership state. Tenant actions acquire the tenant row lock, then recheck authentication inside that transaction. Membership/role operations use the same tenant lock. Responses for tenant writes are sent only after COMMIT. A previously admitted transaction may complete before revocation obtains the lock; requests admitted after revocation commits are denied. Global account lock revokes all sessions and unlocking never resurrects those session tokens.

Account locking is deliberately constrained: a tenant admin cannot globally lock another tenant's administrator or any multi-tenant account. There is no invented platform-superadmin API. Password failure throttling blocks login for five minutes after five failures; explicit account locking is separate. No payment workflow or C03 file is modified. Debt is a simulated tenant database flag, seeded false and changed only by the verification fixture/operator SQL.
