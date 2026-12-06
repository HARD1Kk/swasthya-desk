import logging

import pytest

from app.core.config import settings
from app.core.security import HmacTokenCodec, TokenError, verify_secret
from app.services.storage import LocalFileStorage


def test_register_doctor_normalizes_whitespace_email(client):
    base = {
        "full_name": "Dr. Amit Sen",
        "email": "  Amit.Sen@Clinic.IN ",
        "phone": "+919800000030",
        "registration_number": "MCI-30001",
        "clinic_name": "Sen Clinic",
        "password": "password-123",
        "invite_code": settings.pilot_invite_code,
    }
    assert client.post("/api/v1/doctors/register", json=base).status_code == 201

    dup = {**base, "email": "amit.sen@clinic.in"}
    assert client.post("/api/v1/doctors/register", json=dup).status_code == 409


def test_register_doctor_rejects_whitespace_only_fields(client):
    res = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "   ",
            "email": "valid@clinic.in",
            "phone": "+919800000031",
            "registration_number": "MCI-30002",
            "clinic_name": "Clinic",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    )
    assert res.status_code == 422


def test_upload_signature_rejects_oversized_file(client, tmp_path):
    from app.core.dependencies import get_file_storage
    from app.main import app

    app.dependency_overrides[get_file_storage] = lambda: LocalFileStorage(base_dir=tmp_path)
    try:
        reg = client.post(
            "/api/v1/doctors/register",
            json={
                "full_name": "Dr. Big File",
                "email": "bigfile@clinic.in",
                "phone": "+919800000032",
                "registration_number": "MCI-30003",
                "clinic_name": "Clinic",
                "password": "password-123",
                "invite_code": settings.pilot_invite_code,
            },
        )
        token = reg.json()["access_token"]
        oversized = b"\x89PNG" + (b"0" * (2 * 1024 * 1024 + 1))
        res = client.put(
            "/api/v1/doctors/me/signature",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": ("big.png", oversized, "image/png")},
        )
        assert res.status_code == 400
    finally:
        app.dependency_overrides.pop(get_file_storage, None)


def test_local_storage_blocks_path_traversal(tmp_path):
    storage = LocalFileStorage(base_dir=tmp_path)
    with pytest.raises(ValueError):
        storage.save(file_bytes=b"bad", destination_name="../escape.png")


def test_malformed_token_and_hash_handled_safely():
    codec = HmacTokenCodec()
    for bad_token in ["", "no-dot", "bad.sig", "not!base64.sig"]:
        with pytest.raises(TokenError):
            codec.decode_token(bad_token)

    assert verify_secret("pass", "not-a-valid-hash") is False
    assert verify_secret("pass", "bad$b64!") is False


def test_patient_consent_endpoint_rejects_doctor_token(client):
    reg = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Role Check",
            "email": "rolecheck@clinic.in",
            "phone": "+919800000033",
            "registration_number": "MCI-30004",
            "clinic_name": "Clinic",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    )
    doc_token = reg.json()["access_token"]
    res = client.get(
        "/api/v1/patients/me/consents",
        headers={"Authorization": f"Bearer {doc_token}"},
    )
    assert res.status_code == 403


def test_logging_module_configures_logger(caplog):
    from app.core.logging import configure_logging

    configure_logging("INFO")
    logger = logging.getLogger("app.test")
    with caplog.at_level(logging.INFO):
        logger.info("phase1-log-check")
    assert "phase1-log-check" in caplog.text
