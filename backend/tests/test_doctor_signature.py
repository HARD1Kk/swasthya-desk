from app.core.config import settings
from app.interfaces import FileStorage
from app.main import app
from app.models import AuditLog


def test_local_file_storage_saves_and_reads_bytes(tmp_path):
    from app.services.storage import LocalFileStorage

    storage = LocalFileStorage(base_dir=tmp_path)
    assert isinstance(storage, FileStorage)

    saved_path = storage.save(file_bytes=b"png-bytes", destination_name="signatures/doc1.png")
    assert storage.read(path=saved_path) == b"png-bytes"


def test_upload_doctor_signature_updates_profile_and_audits(client, db_session, tmp_path):
    from app.core.dependencies import get_file_storage
    from app.services.storage import LocalFileStorage

    app.dependency_overrides[get_file_storage] = lambda: LocalFileStorage(base_dir=tmp_path)
    try:
        reg = client.post(
            "/api/v1/doctors/register",
            json={
                "full_name": "Dr. Sneha Iyer",
                "email": "sneha@clinic.in",
                "phone": "+919800000020",
                "registration_number": "MCI-88888",
                "clinic_name": "Iyer Clinic",
                "password": "password-123",
                "invite_code": settings.pilot_invite_code,
            },
        )
        token = reg.json()["access_token"]
        assert reg.json()["doctor"]["has_signature"] is False

        res = client.put(
            "/api/v1/doctors/me/signature",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": ("sig.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
        )
        assert res.status_code == 200
        assert res.json()["has_signature"] is True

        audit = db_session.query(AuditLog).filter_by(action="doctor.signature_uploaded").one()
        assert audit.actor_id == reg.json()["doctor"]["id"]
    finally:
        app.dependency_overrides.pop(get_file_storage, None)


def test_upload_doctor_signature_rejects_non_image(client, tmp_path):
    from app.core.dependencies import get_file_storage
    from app.services.storage import LocalFileStorage

    app.dependency_overrides[get_file_storage] = lambda: LocalFileStorage(base_dir=tmp_path)
    try:
        reg = client.post(
            "/api/v1/doctors/register",
            json={
                "full_name": "Dr. Vikram Joshi",
                "email": "vikram@clinic.in",
                "phone": "+919800000021",
                "registration_number": "MCI-88889",
                "clinic_name": "Joshi Clinic",
                "password": "password-123",
                "invite_code": settings.pilot_invite_code,
            },
        )
        token = reg.json()["access_token"]

        res = client.put(
            "/api/v1/doctors/me/signature",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert res.status_code == 400
    finally:
        app.dependency_overrides.pop(get_file_storage, None)


def test_upload_doctor_signature_requires_auth(client):
    res = client.put(
        "/api/v1/doctors/me/signature",
        files={"file": ("sig.png", b"\x89PNG", "image/png")},
    )
    assert res.status_code in (401, 403)
