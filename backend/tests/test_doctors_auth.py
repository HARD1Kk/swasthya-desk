from app.core.config import settings
from app.models import AuditLog


def test_doctor_register_returns_token_profile_and_audit(client, db_session):
    payload = {
        "full_name": "Dr. Meera Nair",
        "email": "meera@clinic.in",
        "phone": "+919800000001",
        "registration_number": "MCI-12345",
        "clinic_name": "Care Clinic",
        "specialty": "General Medicine",
        "password": "strong-password-123",
        "invite_code": settings.pilot_invite_code,
    }
    res = client.post("/api/v1/doctors/register", json=payload)
    assert res.status_code == 201
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["doctor"]["email"] == "meera@clinic.in"
    assert body["doctor"]["registration_number"] == "MCI-12345"
    assert body["doctor"]["has_signature"] is False

    audit = db_session.query(AuditLog).filter_by(action="doctor.registered").one()
    assert audit.actor_type == "doctor"
    assert audit.resource_id == body["doctor"]["id"]


def test_doctor_register_duplicate_email_returns_409(client):
    payload = {
        "full_name": "Dr. Meera Nair",
        "email": "dup@clinic.in",
        "phone": "+919800000002",
        "registration_number": "MCI-12346",
        "clinic_name": "Care Clinic",
        "password": "strong-password-123",
        "invite_code": settings.pilot_invite_code,
    }
    assert client.post("/api/v1/doctors/register", json=payload).status_code == 201
    assert client.post("/api/v1/doctors/register", json=payload).status_code == 409


def test_doctor_login_valid_and_invalid_credentials(client, db_session):
    client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Raj Patel",
            "email": "raj@clinic.in",
            "phone": "+919800000003",
            "registration_number": "MCI-54321",
            "clinic_name": "Patel Clinic",
            "password": "correct-password",
            "invite_code": settings.pilot_invite_code,
        },
    )

    bad = client.post(
        "/api/v1/doctors/login",
        json={"email": "raj@clinic.in", "password": "wrong-password"},
    )
    assert bad.status_code == 401

    ok = client.post(
        "/api/v1/doctors/login",
        json={"email": "raj@clinic.in", "password": "correct-password"},
    )
    assert ok.status_code == 200
    assert ok.json()["access_token"]
    assert ok.json()["doctor"]["email"] == "raj@clinic.in"

    audit = db_session.query(AuditLog).filter_by(action="doctor.logged_in").one()
    assert audit.actor_id == ok.json()["doctor"]["id"]


def test_doctor_me_requires_valid_doctor_token(client):
    unauth = client.get("/api/v1/doctors/me")
    assert unauth.status_code in (401, 403)

    reg = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Kavita Rao",
            "email": "kavita@clinic.in",
            "phone": "+919800000004",
            "registration_number": "MCI-77777",
            "clinic_name": "Rao Clinic",
            "password": "pass-1234",
            "invite_code": settings.pilot_invite_code,
        },
    )
    token = reg.json()["access_token"]
    me = client.get("/api/v1/doctors/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "Dr. Kavita Rao"
