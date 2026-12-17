import hashlib
import hmac
import base64
import json
import time
import secrets
from app.core.config import settings


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode(), 310000
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        salt, expected = encoded.split("$", 1)
        return hmac.compare_digest(
            hashlib.pbkdf2_hmac(
                "sha256", password.encode(), salt.encode(), 310000
            ).hex(),
            expected,
        )
    except (ValueError, AttributeError):
        return False


def create_token(user_id: int, role: str) -> str:
    payload = (
        base64.urlsafe_b64encode(
            json.dumps(
                {
                    "sub": user_id,
                    "role": role,
                    "exp": int(time.time()) + settings.access_token_minutes * 60,
                }
            ).encode()
        )
        .decode()
        .rstrip("=")
    )
    sig = hmac.new(
        settings.secret_key.encode(), payload.encode(), hashlib.sha256
    ).digest()
    return payload + "." + base64.urlsafe_b64encode(sig).decode().rstrip("=")


def decode_token(token: str) -> dict:
    try:
        payload, signature = token.split(".")
        expected = (
            base64.urlsafe_b64encode(
                hmac.new(
                    settings.secret_key.encode(), payload.encode(), hashlib.sha256
                ).digest()
            )
            .decode()
            .rstrip("=")
        )
        if not hmac.compare_digest(expected, signature):
            raise ValueError()
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if data["exp"] < time.time():
            raise ValueError()
        return data
    except Exception as exc:
        raise ValueError("Invalid or expired token") from exc
