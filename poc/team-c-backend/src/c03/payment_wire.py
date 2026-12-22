"""Sandbox callback parsing shared with the independent mailbox."""
import hashlib
import hmac
import json
import re
from urllib.parse import parse_qsl, urlencode

MOMO_IPN_FIELDS = ("amount", "extraData", "message", "orderId", "orderInfo",
                   "orderType", "partnerCode", "payType", "requestId",
                   "responseTime", "resultCode", "transId")
REFERENCE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")


def digest(key, value, algorithm="sha256"):
    return hmac.new(key.encode(), value.encode(), algorithm).hexdigest()


def authentic(expected, supplied):
    return isinstance(supplied, str) and supplied.isascii() and hmac.compare_digest(expected, supplied.lower())


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate_field")
        result[key] = value
    return result


def object_json(data):
    result = json.loads(data, object_pairs_hook=unique_object)
    if not isinstance(result, dict):
        raise ValueError("invalid_object")
    return result


def unsigned_fields(provider, query, body):
    if provider == "vnpay":
        return unique_object(parse_qsl(query.decode("ascii"), keep_blank_values=True,
                                      strict_parsing=True, max_num_fields=60, errors="strict"))
    envelope = object_json(body)
    if provider == "zalopay":
        if envelope.get("type", 1) != 1 or not isinstance(envelope.get("data"), str):
            raise ValueError("invalid_zalopay_envelope")
        return object_json(envelope["data"])
    if provider == "momo":
        return envelope
    raise ValueError("unknown_provider")


def owner(provider, fields):
    names = {"vnpay": ("vnp_TmnCode", "vnp_TxnRef"), "momo": ("partnerCode", "orderId"),
             "zalopay": ("app_id", "app_trans_id")}
    merchant, ref = (str(fields.get(key, "")) for key in names[provider])
    if not REFERENCE.fullmatch(merchant) or not REFERENCE.fullmatch(ref):
        raise ValueError("invalid_owner_reference")
    return merchant, ref


def amount_vnd(provider, fields):
    raw = str(fields[{"vnpay": "vnp_Amount", "momo": "amount", "zalopay": "amount"}[provider]])
    if not re.fullmatch(r"[0-9]{1,18}", raw):
        raise ValueError("invalid_amount")
    value = int(raw)
    if value < 1 or (provider == "vnpay" and value % 100):
        raise ValueError("invalid_amount")
    return value // 100 if provider == "vnpay" else value


def verify(provider, query, body, secret, access_key=""):
    fields = unsigned_fields(provider, query, body)
    if provider == "vnpay":
        signed = urlencode(sorted((k, v) for k, v in fields.items()
                                  if k not in ("vnp_SecureHash", "vnp_SecureHashType")))
        expected, supplied = digest(secret, signed, "sha512"), fields.get("vnp_SecureHash")
    elif provider == "momo":
        signed = "accessKey=" + access_key + "&" + "&".join(f"{k}={fields[k]}" for k in MOMO_IPN_FIELDS)
        expected, supplied = digest(secret, signed), fields.get("signature")
    else:
        envelope = object_json(body)
        expected, supplied = digest(secret, envelope["data"]), envelope.get("mac")
    if not authentic(expected, supplied):
        raise ValueError("invalid_signature")
    return fields


def delivery_signature(secret, stamp, body):
    return hmac.new(secret.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
