# C02 review notes

The first executed run (20261222-c02-084101) passed 66 integration groups containing 71 distinct negative checks, with zero unauthorized successes. Its output remains preserved. A follow-up review raised the scrypt work factor from N=32768 to N=131072 (r=8,p=1; 128 MiB work memory, 256 MiB API memory ceiling), matching the OWASP baseline recommendation; the final fresh run will verify this configuration. The first-run hashes are not reused.

The C01 evidence harness now enumerates nested src/c02 modules when capturing protected hashes. Original C01 migrations, runtime service logic and historical evidence remain unchanged.

A subsequent authorization review found a lock-scope edge case: a revoked tenant membership row must never authorize global account lock merely because one other membership remains active. The final correction requires the target membership itself to be active; N72 will exercise a revoked secondary membership and verify the other tenant access remains intact. Earlier passing runs lacked this specific negative case and are retained as narrower evidence. This correction will be included in the final C02 rerun.

Final implementation correction: /members/:userId/lock now rejects inactive target memberships, preventing a former tenant from globally locking a user active elsewhere. N72 covers this exact case, while P11 confirms the other tenant remains accessible. P10 also verifies the browser callback with the HttpOnly transaction cookie and no manually supplied Bearer header. The prior C01 run completed 8 unit / 19 integration / 14 independent checks before this C02-only branch correction; its runtime files are not used by the anonymous C01 profile.

Final verification (20261222-c02-lockscope-110037) PASS: N72 denied the revoked-tenant lock attempt with 403 and the other tenant remained accessible. P10 browser-cookie-only link callback passed. Total 72 negative checks, zero unauthorized successes, 66 integration groups, 12 positive workflows, 3 units.
