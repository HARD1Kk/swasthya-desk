from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class TokenPayload:
    sub: str
    role: str
    exp: int


@runtime_checkable
class SecretHasher(Protocol):
    """Interface for password/PIN hashing (e.g., scrypt today, argon2/bcrypt later)."""

    def hash(self, secret: str) -> str: ...

    def verify(self, secret: str, stored_hash: str) -> bool: ...


@runtime_checkable
class TokenCodec(Protocol):
    """Interface for auth tokens (e.g., HMAC today, JWT/OAuth later)."""

    def create_token(
        self,
        *,
        subject: str,
        role: str,
        expires_in_seconds: int = ...,
    ) -> str: ...

    def decode_token(self, token: str) -> TokenPayload: ...
