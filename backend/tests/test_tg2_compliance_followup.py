from app.core.config import settings
from app.core.security import create_access_token
from app.models import AuditLog, Patient


def _setup_doctor_and_patient(client, *, email="doc.tg2@clinic.in"):
    doc = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Consent",
            "email": email,
            "phone": "+919800000801",
            "registration_number": "MCI-81001",
            "clinic_name": "Consent Clinic",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    ).json()
    headers = {"Authorization": f"Bearer {doc['access_token']}"}
    pat = client.post(
        "/api/v1/patients",
        headers=headers,
        json={
            "full_name": "Sita Verma",
            "age": 45,
            "sex": "F",
            "phone": "+919811116666",
            "email": "sita@example.com",
        },
    ).json()
    return headers, pat


def test_doctor_records_care_records_consent_and_cross_clinic_404(client):
    h1, pat = _setup_doctor_and_patient(client, email="doc.tg2.a@clinic.in")
    d2 = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Other",
            "email": "doc.tg2.b@clinic.in",
            "phone": "+919800000802",
            "registration_number": "MCI-81002",
            "clinic_name": "Other Clinic",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    ).json()
    h2 = {"Authorization": f"Bearer {d2['access_token']}"}

    # Cross-clinic doctor gets 404
    cross = client.put(
        f"/api/v1/patients/{pat['id']}/consents/care_records",
        headers=h2,
        json={"granted": True},
    )
    assert cross.status_code == 404

    ok = client.put(
        f"/api/v1/patients/{pat['id']}/consents/care_records",
        headers=h1,
        json={"granted": True, "consent_version": "dpdp-v1", "channel": "clinic_desk"},
    )
    assert ok.status_code == 200
    assert ok.json()["purpose"] == "care_records"
    assert ok.json()["granted"] is True
    assert ok.json()["recorded_by"] == "doctor"


def test_append_only_consent_history_preserved_on_withdrawal(client):
    h1, pat = _setup_doctor_and_patient(client, email="doc.hist@clinic.in")
    pat_headers = {"Authorization": f"Bearer {create_access_token(subject=pat['id'], role='patient')}"}

    client.put(
        f"/api/v1/patients/{pat['id']}/consents/whatsapp_share",
        headers=h1,
        json={"granted": True, "consent_version": "dpdp-v1", "channel": "clinic_desk"},
    )
    client.put(
        "/api/v1/patients/me/consents/whatsapp_share",
        headers=pat_headers,
        json={"granted": False, "consent_version": "dpdp-v1", "channel": "patient_portal"},
    )
    client.put(
        "/api/v1/patients/me/consents/whatsapp_share",
        headers=pat_headers,
        json={"granted": True, "consent_version": "dpdp-v2", "channel": "patient_portal"},
    )

    hist = client.get("/api/v1/patients/me/consents/history", headers=pat_headers)
    assert hist.status_code == 200
    events = hist.json()
    assert len(events) == 3
    assert [e["granted"] for e in events] == [True, False, True]
    assert [e["consent_version"] for e in events] == ["dpdp-v1", "dpdp-v1", "dpdp-v2"]


def test_patient_me_and_anonymize_preserves_audit_records(client, db_session):
    _, pat = _setup_doctor_and_patient(client, email="doc.me@clinic.in")
    pat_headers = {"Authorization": f"Bearer {create_access_token(subject=pat['id'], role='patient')}"}

    me = client.get("/api/v1/patients/me", headers=pat_headers)
    assert me.status_code == 200
    assert me.json()["full_name"] == "Sita Verma"

    deleted = client.delete("/api/v1/patients/me", headers=pat_headers)
    assert deleted.status_code == 204

    # Token no longer works after anonymization
    assert client.get("/api/v1/patients/me", headers=pat_headers).status_code == 401

    db_pat = db_session.get(Patient, pat["id"])
    assert db_pat is not None
    assert db_pat.is_deleted is True
    assert db_pat.full_name == "Deleted Patient"
    assert db_pat.email is None

    assert db_session.query(AuditLog).filter_by(action="patient.anonymized", patient_id=pat["id"]).count() == 1
