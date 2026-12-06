from app.core.config import settings
from app.models import AuditLog, CarePlan, LoyaltyRecord, SuggestedTest


def _setup_doctor_and_patient(client, *, email="doc.visit@clinic.in"):
    doc = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Visit One",
            "email": email,
            "phone": "+919800000301",
            "registration_number": "MCI-70001",
            "clinic_name": "Visit Clinic",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    ).json()
    headers = {"Authorization": f"Bearer {doc['access_token']}"}
    pat = client.post(
        "/api/v1/patients",
        headers=headers,
        json={
            "full_name": "Priya Nair",
            "age": 31,
            "sex": "F",
            "phone": "+919811113333",
        },
    ).json()
    return headers, pat


def test_create_visit_creates_only_visit_and_audits_without_clinical_text(client, db_session):
    headers, pat = _setup_doctor_and_patient(client)

    res = client.post(
        "/api/v1/visits",
        headers=headers,
        json={
            "patient_id": pat["id"],
            "chief_complaint": "Fever and body ache for 2 days",
            "diagnosis": "Viral fever",
            "clinical_notes": "Hydration advised",
            "follow_up_date": "2026-12-10",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["patient_id"] == pat["id"]
    assert body["status"] == "arrived"
    assert body["diagnosis"] == "Viral fever"

    # TG3 Acceptance #6: no care plan, tests, or loyalty change
    assert db_session.query(CarePlan).count() == 0
    assert db_session.query(SuggestedTest).count() == 0
    assert db_session.query(LoyaltyRecord).count() == 0

    audit = db_session.query(AuditLog).filter_by(action="visit.created").one()
    assert audit.resource_id == body["id"]
    assert "Viral fever" not in str(audit.details)
    assert "Fever" not in str(audit.details)


def test_cross_clinic_visit_creation_returns_404(client):
    _, pat = _setup_doctor_and_patient(client, email="doc.visit.a@clinic.in")
    other = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Other Clinic",
            "email": "doc.visit.b@clinic.in",
            "phone": "+919800000302",
            "registration_number": "MCI-70002",
            "clinic_name": "Other Clinic",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    ).json()
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}

    res = client.post(
        "/api/v1/visits",
        headers=other_headers,
        json={
            "patient_id": pat["id"],
            "chief_complaint": "Headache",
        },
    )
    assert res.status_code == 404
