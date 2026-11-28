from __future__ import annotations

import hashlib
import hmac
import re

PHONE_RE = re.compile(r"^\+8801[3-9]\d{8}$")


def normalize_phone(phone: str) -> str:
    value = re.sub(r"[\s()-]", "", phone)
    if value.startswith("00880"):
        value = "+" + value[2:]
    elif value.startswith("8801"):
        value = "+" + value
    elif value.startswith("01"):
        value = "+88" + value
    if not PHONE_RE.fullmatch(value):
        raise ValueError("phone must be a valid Bangladesh E.164 number")
    return value


def phone_hash(phone: str, pepper: str) -> str:
    return hmac.new(pepper.encode(), normalize_phone(phone).encode(), hashlib.sha256).hexdigest()


def phone_masked(phone: str) -> str:
    value = normalize_phone(phone)
    return f"{value[:6]}*****{value[-3:]}"


def sign_webhook(timestamp: str, body: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_webhook(timestamp: str, body: bytes, signature: str, secret: str, now: int, max_drift: int = 300) -> bool:
    try:
        if abs(now - int(timestamp)) > max_drift:
            return False
    except (TypeError, ValueError):
        return False
    return hmac.compare_digest(sign_webhook(timestamp, body, secret), signature)


def sign_sip_token(call_sid: str, timestamp: str, secret: str) -> str:
    message = f"{call_sid}.{timestamp}".encode()
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify_sip_token(call_sid: str, timestamp: str, token: str, secret: str, now: int, max_ttl: int = 120) -> bool:
    try:
        if abs(now - int(timestamp)) > max_ttl:
            return False
    except (TypeError, ValueError):
        return False
    expected = sign_sip_token(call_sid, timestamp, secret)
    return hmac.compare_digest(expected, token)
