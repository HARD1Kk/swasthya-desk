import pytest

from app.core.security import create_access_token
from app.models import AuditLog, Clinic, Consent, Patient


def _create_patient(db_session, *, code="PAT-100", phone="+919811111111") -> Patient:
    clinic = Clinic(name="Compliance Clinic")
    db_session.add(clinic)
    db_session.flush()

    patient = Patient(
        clinic_id=clinic.id,
        patient_code=code,
        full_name="Aarav Gupta",
        age=29,
        sex="M",
        phone=phone,
    )
    db_session.add(patient)
    db_session.commit()
    return patient


def test_set_consent_grants_and_withdraws_with_audit_logs(db_session):
    from app.services.compliance_service import ConsentPurpose, has_consent, set_consent

    patient = _create_patient(db_session)

    assert has_consent(db_session, patient_id=patient.id, purpose=ConsentPurpose.WHATSAPP_SHARE) is False

    set_consent(
        db_session,
        patient_id=patient.id,
        purpose=ConsentPurpose.WHATSAPP_SHARE,
        granted=True,
        recorded_by="doctor",
        actor_id="doc-1",
    )
    assert has_consent(db_session, patient_id=patient.id, purpose=ConsentPurpose.WHATSAPP_SHARE) is True

    set_consent(
        db_session,
        patient_id=patient.id,
        purpose=ConsentPurpose.WHATSAPP_SHARE,
        granted=False,
        recorded_by="patient",
        actor_id=patient.id,
    )
    assert has_consent(db_session, patient_id=patient.id, purpose=ConsentPurpose.WHATSAPP_SHARE) is False

    assert db_session.query(Consent).filter_by(patient_id=patient.id).count() == 1
    actions = [
        row.action
        for row in db_session.query(AuditLog)
        .filter_by(patient_id=patient.id)
        .order_by(AuditLog.created_at.asc())
        .all()
    ]
    assert actions == ["consent.granted", "consent.withdrawn"]


def test_require_consent_raises_when_missing_or_withdrawn(db_session):
    from app.services.compliance_service import (
        ConsentPurpose,
        ConsentRequiredError,
        require_consent,
        set_consent,
    )

    patient = _create_patient(db_session, code="PAT-101", phone="+919811111112")

    with pytest.raises(ConsentRequiredError):
        require_consent(db_session, patient_id=patient.id, purpose=ConsentPurpose.AI_REPORT_EXPLANATION)

    set_consent(
        db_session,
        patient_id=patient.id,
        purpose=ConsentPurpose.AI_REPORT_EXPLANATION,
        granted=True,
        recorded_by="patient",
        actor_id=patient.id,
    )
    require_consent(db_session, patient_id=patient.id, purpose=ConsentPurpose.AI_REPORT_EXPLANATION)


def test_patient_consent_endpoints_get_and_put(client, db_session):
    patient = _create_patient(db_session, code="PAT-102", phone="+919811111113")
    token = create_access_token(subject=patient.id, role="patient")
    headers = {"Authorization": f"Bearer {token}"}

    put_res = client.put(
        "/api/v1/patients/me/consents/whatsapp_share",
        headers=headers,
        json={"granted": True},
    )
    assert put_res.status_code == 200
    assert put_res.json()["purpose"] == "whatsapp_share"
    assert put_res.json()["granted"] is True

    get_res = client.get("/api/v1/patients/me/consents", headers=headers)
    assert get_res.status_code == 200
    items = get_res.json()
    assert len(items) == 1
    assert items[0]["purpose"] == "whatsapp_share"

    bad_res = client.put(
        "/api/v1/patients/me/consents/unknown_purpose",
        headers=headers,
        json={"granted": True},
    )
    assert bad_res.status_code == 422
