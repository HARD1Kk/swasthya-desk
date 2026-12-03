import pytest

from app.core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    hash_secret,
    verify_secret,
)


def test_hash_and_verify_secret():
    hashed = hash_secret("clinic-pass-123")
    assert hashed != "clinic-pass-123"
    assert verify_secret("clinic-pass-123", hashed) is True
    assert verify_secret("wrong-pass", hashed) is False


def test_create_and_decode_token():
    token = create_access_token(subject="doc-123", role="doctor")
    payload = decode_access_token(token)
    assert payload.sub == "doc-123"
    assert payload.role == "doctor"


def test_tampered_token_rejected():
    token = create_access_token(subject="doc-123", role="doctor")
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    with pytest.raises(TokenError):
        decode_access_token(tampered)


def test_expired_token_rejected():
    token = create_access_token(subject="pat-123", role="patient", expires_in_seconds=-5)
    with pytest.raises(TokenError):
        decode_access_token(token)
