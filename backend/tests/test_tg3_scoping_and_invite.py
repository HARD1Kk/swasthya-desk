from datetime import date

import pytest

from app.core.config import settings
from app.models import AccessLink


def test_doctor_register_requires_valid_invite_code(client):
    payload = {
        "full_name": "Dr. Invite Test",
        "email": "invite@clinic.in",
        "phone": "+919800000201",
        "registration_number": "MCI-90001",
        "clinic_name": "Invite Clinic",
        "password": "password-123",
    }
    missing = client.post("/api/v1/doctors/register", json=payload)
    assert missing.status_code in (403, 422)

    wrong = client.post(
        "/api/v1/doctors/register",
        json={**payload, "invite_code": "WRONG-CODE"},
    )
    assert wrong.status_code == 403

    ok = client.post(
        "/api/v1/doctors/register",
        json={**payload, "invite_code": settings.pilot_invite_code},
    )
    assert ok.status_code == 201
    assert ok.json()["doctor"]["clinic_id"]


def test_unset_pilot_invite_code_blocks_registration(client, monkeypatch):
    monkeypatch.setattr(settings, "pilot_invite_code", "")
    res = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Blocked",
            "email": "blocked@clinic.in",
            "phone": "+919800000299",
            "registration_number": "MCI-90099",
            "clinic_name": "Blocked Clinic",
            "password": "password-123",
            "invite_code": "PILOT-2026",
        },
    )
    assert res.status_code == 403


def test_patient_create_accepts_date_of_birth_and_scopes_by_clinic(client):
    doc1 = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Clinic One",
            "email": "doc1@clinic.in",
            "phone": "+919800000202",
            "registration_number": "MCI-90002",
            "clinic_name": "Clinic One",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    ).json()
    doc2 = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Clinic Two",
            "email": "doc2@clinic.in",
            "phone": "+919800000203",
            "registration_number": "MCI-90003",
            "clinic_name": "Clinic Two",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    ).json()

    h1 = {"Authorization": f"Bearer {doc1['access_token']}"}
    h2 = {"Authorization": f"Bearer {doc2['access_token']}"}

    pat = client.post(
        "/api/v1/patients",
        headers=h1,
        json={
            "full_name": "Meena Kumari",
            "age": 36,
            "sex": "F",
            "phone": "+919811119999",
            "date_of_birth": "1990-05-14",
        },
    )
    assert pat.status_code == 201
    assert pat.json()["date_of_birth"] == date(1990, 5, 14).isoformat()

    # Clinic 2 cannot see Clinic 1's patient
    search_c2 = client.get("/api/v1/patients?q=Meena", headers=h2)
    assert search_c2.status_code == 200
    assert search_c2.json() == []


def test_access_links_table_exists(db_session):
    assert db_session.query(AccessLink).count() == 0


@pytest.mark.parametrize(
    ("method", "path_template", "body"),
    [
        ("POST", "/api/v1/visits", {"patient_id": "{patient_id}", "chief_complaint": "Fever"}),
        ("POST", "/api/v1/prescriptions", {"visit_id": "{visit_id}", "items": []}),
        ("GET", "/api/v1/prescriptions/{rx_id}", None),
        ("PUT", "/api/v1/prescriptions/{rx_id}", {"instructions": "x", "items": []}),
        ("POST", "/api/v1/prescriptions/{rx_id}/finalize", None),
        ("POST", "/api/v1/prescriptions/{rx_id}/amend", None),
        ("GET", "/api/v1/visits/{visit_id}/prescriptions", None),
        ("DELETE", "/api/v1/medicine-templates/{tpl_id}", None),
    ],
)
def test_every_clinic_scoped_endpoint_returns_404_cross_clinic(client, method, path_template, body):
    d1 = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Scope A",
            "email": "scope.a@clinic.in",
            "phone": "+919800000701",
            "registration_number": "MCI-71001",
            "clinic_name": "Scope A Clinic",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    ).json()
    h1 = {"Authorization": f"Bearer {d1['access_token']}"}
    pat = client.post(
        "/api/v1/patients",
        headers=h1,
        json={"full_name": "Scope Patient", "age": 30, "sex": "M", "phone": "+919811117777"},
    ).json()
    visit = client.post(
        "/api/v1/visits",
        headers=h1,
        json={"patient_id": pat["id"], "chief_complaint": "Cough"},
    ).json()
    rx = client.post(
        "/api/v1/prescriptions",
        headers=h1,
        json={"visit_id": visit["id"], "items": []},
    ).json()
    tpl = client.post(
        "/api/v1/medicine-templates",
        headers=h1,
        json={
            "generic_name": "Paracetamol",
            "dosage": "500mg",
            "frequency": "1-0-1",
            "duration": "3 days",
        },
    ).json()

    d2 = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Scope B",
            "email": "scope.b@clinic.in",
            "phone": "+919800000702",
            "registration_number": "MCI-71002",
            "clinic_name": "Scope B Clinic",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    ).json()
    h2 = {"Authorization": f"Bearer {d2['access_token']}"}

    ids = {
        "patient_id": pat["id"],
        "visit_id": visit["id"],
        "rx_id": rx["id"],
        "tpl_id": tpl["id"],
    }
    path = path_template.format(**ids)
    payload = (
        {k: (v.format(**ids) if isinstance(v, str) else v) for k, v in body.items()}
        if body is not None
        else None
    )
    res = client.request(method, path, headers=h2, json=payload)
    assert res.status_code == 404
