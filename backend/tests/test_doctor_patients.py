from app.core.config import settings
from app.models import AuditLog


def _register_and_get_doctor_headers(client, email="doc.pat@clinic.in") -> dict[str, str]:
    res = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Neha Verma",
            "email": email,
            "phone": "+919800000100",
            "registration_number": "MCI-60001",
            "clinic_name": "Verma Clinic",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    )
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_doctor_creates_patient_and_allows_shared_family_phone(client, db_session):
    headers = _register_and_get_doctor_headers(client)

    first = client.post(
        "/api/v1/patients",
        headers=headers,
        json={
            "full_name": "Sunita Devi",
            "age": 58,
            "sex": "F",
            "phone": "+919811112222",
        },
    )
    assert first.status_code == 201
    p1 = first.json()
    assert p1["patient_code"].startswith("PAT-")
    assert p1["full_name"] == "Sunita Devi"

    # Second family member sharing the exact same WhatsApp/mobile number
    second = client.post(
        "/api/v1/patients",
        headers=headers,
        json={
            "full_name": "Rohan Kumar",
            "age": 10,
            "sex": "M",
            "phone": "+919811112222",
        },
    )
    assert second.status_code == 201
    p2 = second.json()
    assert p2["id"] != p1["id"]
    assert p2["patient_code"] != p1["patient_code"]

    audits = db_session.query(AuditLog).filter_by(action="patient.created").all()
    assert len(audits) == 2


def test_doctor_searches_patients_by_phone_name_or_code(client):
    headers = _register_and_get_doctor_headers(client, email="doc.search@clinic.in")

    created = client.post(
        "/api/v1/patients",
        headers=headers,
        json={
            "full_name": "Kiran Rao",
            "age": 41,
            "sex": "M",
            "phone": "+919822223333",
        },
    ).json()

    by_phone = client.get("/api/v1/patients?q=9822223333", headers=headers)
    assert by_phone.status_code == 200
    assert len(by_phone.json()) == 1
    assert by_phone.json()[0]["id"] == created["id"]

    by_name = client.get("/api/v1/patients?q=kiran", headers=headers)
    assert by_name.status_code == 200
    assert len(by_name.json()) == 1

    by_code = client.get(f"/api/v1/patients?q={created['patient_code']}", headers=headers)
    assert by_code.status_code == 200
    assert len(by_code.json()) == 1


def test_patient_lookup_requires_doctor_auth(client):
    res = client.post(
        "/api/v1/patients",
        json={"full_name": "Test", "age": 20, "sex": "M", "phone": "+919800000111"},
    )
    assert res.status_code in (401, 403)
