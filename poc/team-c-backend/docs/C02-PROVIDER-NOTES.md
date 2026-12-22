# C02 provider feasibility notes

Status: Google is the representative target provider. Real Google OAuth client credentials and a registered redirect were not available. The executed environment is a controlled local OIDC provider, not Google verification.

## Official references consulted on 22 December 2026

- [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect?hl=en): client registration, code exchange, state/nonce and token-validation requirements.
- [openid-client authorizationCodeGrant](https://github.com/panva/openid-client/blob/main/docs/functions/authorizationCodeGrant.md): authorization response and PKCE/state/nonce checks.
- [openid-client signature checks](https://github.com/panva/openid-client/blob/main/docs/functions/enableNonRepudiationChecks.md): explicitly enable ID-token signature validation using provider JWKS.
- [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): selected scrypt baseline N=2^17,r=8,p=1.

The installed openid-client and jose versions are locked in package-lock.json. Google issuer defaults to https://accounts.google.com. Configure a registered client ID, client secret and an exact redirect URI ending /api/oidc/callback. C02_PUBLIC_URL controls the callback origin; HTTPS enables Secure on the HttpOnly SameSite=Lax transaction cookie. HTTPS is mandatory for a non-mock issuer. Google consent screen, account policy, refresh tokens, real browser consent and deployment redirect handling are NOT VERIFIED.

## Implemented flow

Code flow with S256 PKCE; fresh state/nonce; browser-bound digest; five-minute single-use transaction; issuer discovery and RS256 signature checks; audience/issuer/expiry/nonce validation through openid-client. Start login or link with POST. Linking requires a valid local session and rechecks the captured user/session on callback. Database uniqueness prevents the same (issuer,subject) from linking twice. Email is never an account-linking authority, even if the provider marks it verified. Login accepts only an identity explicitly linked beforehand. Account lock and session revocation are rechecked on OAuth paths.

Tokens are handled server-side and never added to application request logs or audit payloads. The local access token is not a provider access token. No provider refresh token is requested or stored. Local sessions expire after one hour and logout revokes the current session; reauthentication obtains a new one.

## Controlled-provider boundaries

compose.oidc-test.yaml adds a local provider using jose-generated ephemeral RS256 keys and a runtime JWKS endpoint. Its authorization endpoint is deliberately test-controlled: synthetic subject selection and invalid-claim modes are available to tests, and it does not authenticate a real person. The code store enforces one-time code consumption and S256 verifier matching. It simulates bad nonce, issuer, audience, signature, expiry and token-endpoint denial. This is verification of the relying party's protocol/account-linking behavior only.

The mock override must never be enabled for shared/deployed software. Default C02 profile uses Google's HTTPS issuer with no embedded real credentials and fails OIDC operations until configured. Provider private keys stay only in process memory; fixture passwords/session/invitation/code values are generated per run and not included in saved evidence.

## Feasibility decision

Feasible within the measured local protocol environment using established libraries. Real Google configuration and consent/redirect validation remain a deployment prerequisite, not a passed test. No production-security, official FR/NFR or SLO claim follows from these local results.
