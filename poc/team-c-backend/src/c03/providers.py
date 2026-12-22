"""Payment provider adapter layer.

ONLY the LOCAL MOCK provider is implemented and executable here. The VNPay,
MoMo and ZaloPay adapters are credential-gated placeholders: they never call a
network endpoint and raise ProviderNotConfiguredError listing the exact missing
environment variables. Their official-doc research lives in
experiments/C03/provider-matrix.md (live sandbox work deferred).

HMAC-SHA256 in this module is standard-library, defensive use for signing and
verifying LOCAL MOCK callback payloads only. It does not represent any real
provider's signature scheme.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import datetime, timezone
from typing import Any

from .errors import ProviderNotConfiguredError, SignatureError, ValidationError

MOCK_PROVIDER = "mock"
MOCK_DEFAULT_SECRET = "c03-local-mock-secret-not-for-production"
MOCK_REQUIRED_FIELDS = (
    "provider", "event_id", "order_ref", "txn_ref", "amount_minor",
    "currency", "status", "paid_at", "event_time", "signature",
)
MOCK_CALLBACK_STATUSES = ("succeeded", "failed")

# Exact env names required before any live sandbox adapter work can begin.
REAL_PROVIDER_REQUIRED_ENV: dict[str, list[str]] = {
    "vnpay": ["VNPAY_TMN_CODE", "VNPAY_HASH_SECRET", "VNPAY_SANDBOX_URL"],
    "momo": [
        "MOMO_PARTNER_CODE", "MOMO_ACCESS_KEY", "MOMO_SECRET_KEY",
        "MOMO_SANDBOX_ENDPOINT",
    ],
    "zalopay": ["ZALOPAY_APP_ID", "ZALOPAY_KEY1", "ZALOPAY_KEY2", "ZALOPAY_SANDBOX_ENDPOINT"],
}


def mock_secret() -> str:
    return os.environ.get("C03_MOCK_SECRET", MOCK_DEFAULT_SECRET)


def canonical_payload(payload: dict[str, Any]) -> bytes:
    """Deterministic JSON without the `signature` field."""
    body = {k: v for k, v in payload.items() if k != "signature"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def payload_digest(payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_payload(payload)).hexdigest()


def sign_mock_payload(payload: dict[str, Any], secret: str | None = None) -> str:
    key = (secret if secret is not None else mock_secret()).encode("utf-8")
    return hmac.new(key, canonical_payload(payload), hashlib.sha256).hexdigest()


def verify_mock_signature(payload: dict[str, Any], secret: str | None = None) -> bool:
    sig = payload.get("signature")
    if not isinstance(sig, str) or len(sig) != 64 or not sig.isascii():
        return False
    expected = sign_mock_payload(payload, secret)
    return hmac.compare_digest(sig.lower(), expected)


class MockProvider:
    """Local mock only. No network, no real money, no provider-side guarantees."""

    name = MOCK_PROVIDER

    def create_payment(self, order: dict[str, Any]) -> dict[str, Any]:
        return {
            "provider": self.name,
            "order_ref": order["order_ref"],
            "checkout_url": f"mock://checkout/{order['order_ref']}",
            "mock_only": True,
        }

    def verify_callback_signature(self, payload: dict[str, Any]) -> bool:
        return verify_mock_signature(payload)

    def normalize_callback(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "provider": payload["provider"],
            "event_id": payload["event_id"],
            "order_ref": payload["order_ref"],
            "txn_ref": payload["txn_ref"],
            "amount_minor": payload["amount_minor"],
            "currency": payload["currency"],
            "status": payload["status"],
            "paid_at": parse_iso(payload["paid_at"]),
            "event_time": parse_iso(payload["event_time"]),
        }


class UnconfiguredSandboxProvider:
    """Placeholder for VNPay/MoMo/ZaloPay: documents blockers, performs no I/O."""

    def __init__(self, name: str):
        self.name = name
        self.required_env = REAL_PROVIDER_REQUIRED_ENV[name]

    def missing_env(self) -> list[str]:
        return [k for k in self.required_env if not os.environ.get(k)]

    def _blocked(self):
        missing = self.missing_env()
        if missing:
            raise ProviderNotConfiguredError(self.name, missing)
        raise ProviderNotConfiguredError(
            self.name,
            ["(env names present, but live sandbox adapter is intentionally not implemented in this PoC)"],
        )

    def create_payment(self, order: dict[str, Any]) -> dict[str, Any]:
        self._blocked()

    def verify_callback_signature(self, payload: dict[str, Any]) -> bool:
        self._blocked()

    def normalize_callback(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._blocked()


def parse_iso(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValidationError("timestamp must be an ISO-8601 string", code="invalid_timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError("invalid ISO-8601 timestamp", code="invalid_timestamp") from exc
    if parsed.tzinfo is None:
        raise ValidationError("timestamp must include a timezone offset", code="invalid_timestamp")
    return parsed.astimezone(timezone.utc)


def get_provider(name: str):
    if name == MOCK_PROVIDER:
        return MockProvider()
    if name in REAL_PROVIDER_REQUIRED_ENV:
        if os.getenv("PAYMENT_ENV") == "sandbox":
            from .sandbox import SANDBOX_PROVIDERS
            return SANDBOX_PROVIDERS[name]()
        return UnconfiguredSandboxProvider(name)
    raise ValidationError(f"unknown provider: {name}", code="unknown_provider")


def validate_callback_shape(payload: Any) -> None:
    """Reject malformed payloads before any signature or DB work."""
    if not isinstance(payload, dict):
        raise ValidationError("callback payload must be a JSON object", code="invalid_payload")
    missing = [f for f in MOCK_REQUIRED_FIELDS if f not in payload]
    if missing:
        raise ValidationError(f"missing callback fields: {', '.join(missing)}", code="invalid_payload")
    if payload["provider"] != MOCK_PROVIDER:
        raise ValidationError("payload provider mismatch", code="provider_mismatch")
    if not isinstance(payload["event_id"], str) or not (1 <= len(payload["event_id"]) <= 128):
        raise ValidationError("invalid event_id", code="invalid_payload")
    for key in ("order_ref", "txn_ref"):
        value = payload[key]
        if not isinstance(value, str) or not (1 <= len(value) <= 128):
            raise ValidationError(f"invalid {key}", code="invalid_payload")
    if isinstance(payload["amount_minor"], bool) or not isinstance(payload["amount_minor"], int):
        raise ValidationError("amount_minor must be an integer", code="invalid_payload")
    if payload["status"] not in MOCK_CALLBACK_STATUSES:
        raise ValidationError("unsupported callback status", code="invalid_payload")
    if not isinstance(payload["currency"], str) or len(payload["currency"]) != 3:
        raise ValidationError("invalid currency", code="invalid_payload")


def build_mock_callback(
    payment: dict[str, Any],
    *,
    event_id: str,
    txn_ref: str | None = None,
    amount_minor: int | None = None,
    currency: str | None = None,
    status: str = "succeeded",
    paid_at: datetime | None = None,
    event_time: datetime | None = None,
    secret: str | None = None,
) -> dict[str, Any]:
    """Simulate a provider-side signed callback for a pending payment row.

    Test/tooling helper only: it never talks to a real provider.
    """
    paid = paid_at or datetime.now(timezone.utc)
    occurred = event_time or paid
    payload: dict[str, Any] = {
        "provider": MOCK_PROVIDER,
        "event_id": event_id,
        "order_ref": payment["provider_order_ref"],
        "txn_ref": txn_ref or f"MOCKTXN-{payment['id']}",
        "amount_minor": payment["amount_minor"] if amount_minor is None else amount_minor,
        "currency": payment["currency"] if currency is None else currency,
        "status": status,
        "paid_at": paid.isoformat(),
        "event_time": occurred.isoformat(),
    }
    payload["signature"] = sign_mock_payload(payload, secret)
    return payload


__all__ = [
    "MOCK_PROVIDER", "MOCK_REQUIRED_FIELDS", "REAL_PROVIDER_REQUIRED_ENV",
    "MockProvider", "UnconfiguredSandboxProvider", "get_provider",
    "canonical_payload", "payload_digest", "sign_mock_payload", "verify_mock_signature",
    "parse_iso", "validate_callback_shape", "build_mock_callback", "SignatureError",
]
