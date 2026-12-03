import base64
import hashlib
import hmac
import json
import secrets
import time

from app.core.config import settings
from app.interfaces import TokenPayload

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_DEFAULT_TTL_SECONDS = 60 * 60 * 12  # 12 hours


class TokenError(ValueError):
    """Raised when an access token is malformed, expired, or has an invalid signature."""


class ScryptSecretHasher:
    """Zero-dependency scrypt password/PIN hasher."""

    def hash(self, secret: str) -> str:
        salt = secrets.token_bytes(16)
        digest = hashlib.scrypt(
            secret.encode("utf-8"),
            salt=salt,
            n=_SCRYPT_N,
            r=_SCRYPT_R,
            p=_SCRYPT_P,
        )
        return f"{base64.urlsafe_b64encode(salt).decode()}${base64.urlsafe_b64encode(digest).decode()}"

    def verify(self, secret: str, stored_hash: str) -> bool:
        try:
            salt_b64, digest_b64 = stored_hash.split("$", 1)
            salt = base64.urlsafe_b64decode(salt_b64.encode())
            expected = base64.urlsafe_b64decode(digest_b64.encode())
        except ValueError:
            return False

        actual = hashlib.scrypt(
            secret.encode("utf-8"),
            salt=salt,
            n=_SCRYPT_N,
            r=_SCRYPT_R,
            p=_SCRYPT_P,
        )
        return hmac.compare_digest(actual, expected)


class HmacTokenCodec:
    """Zero-dependency HMAC-SHA256 bearer token codec."""

    def __init__(self, secret_key: str | None = None) -> None:
        self._secret_key = secret_key or settings.secret_key

    def _sign(self, data: bytes) -> str:
        sig = hmac.new(self._secret_key.encode("utf-8"), data, hashlib.sha256).digest()
        return base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")

    @staticmethod
    def _b64encode(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")

    @staticmethod
    def _b64decode(segment: str) -> bytes:
        padding = "=" * (-len(segment) % 4)
        return base64.urlsafe_b64decode(segment + padding)

    def create_token(
        self,
        *,
        subject: str,
        role: str,
        expires_in_seconds: int = _DEFAULT_TTL_SECONDS,
    ) -> str:
        payload = {"sub": subject, "role": role, "exp": int(time.time()) + expires_in_seconds}
        encoded_payload = self._b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        signature = self._sign(encoded_payload.encode("ascii"))
        return f"{encoded_payload}.{signature}"

    def decode_token(self, token: str) -> TokenPayload:
        try:
            encoded_payload, signature = token.split(".", 1)
        except ValueError as exc:
            raise TokenError("Malformed token") from exc

        expected_sig = self._sign(encoded_payload.encode("ascii"))
        if not hmac.compare_digest(signature, expected_sig):
            raise TokenError("Invalid token signature")

        try:
            data = json.loads(self._b64decode(encoded_payload))
            payload = TokenPayload(sub=str(data["sub"]), role=str(data["role"]), exp=int(data["exp"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise TokenError("Invalid token payload") from exc

        if payload.exp < int(time.time()):
            raise TokenError("Token expired")
        return payload


_default_hasher = ScryptSecretHasher()
_default_codec = HmacTokenCodec()


def hash_secret(secret: str) -> str:
    return _default_hasher.hash(secret)


def verify_secret(secret: str, stored_hash: str) -> bool:
    return _default_hasher.verify(secret, stored_hash)


def create_access_token(
    *,
    subject: str,
    role: str,
    expires_in_seconds: int = _DEFAULT_TTL_SECONDS,
) -> str:
    return _default_codec.create_token(
        subject=subject,
        role=role,
        expires_in_seconds=expires_in_seconds,
    )


def decode_access_token(token: str) -> TokenPayload:
    return _default_codec.decode_token(token)
