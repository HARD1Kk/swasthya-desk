import pytest
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.models import Clinic, Consent, Patient


def test_consent_unique_per_patient_and_purpose(db_session):
    clinic = Clinic(name="Test Clinic")
    db_session.add(clinic)
    db_session.flush()

    patient = Patient(
        clinic_id=clinic.id,
        patient_code="PAT-001",
        full_name="Asha Sharma",
        age=34,
        sex="F",
        phone="+919876543210",
    )
    db_session.add(patient)
    db_session.commit()

    first = Consent(
        patient_id=patient.id,
        purpose="whatsapp_share",
        granted=True,
        recorded_by="doctor",
    )
    duplicate = Consent(
        patient_id=patient.id,
        purpose="whatsapp_share",
        granted=False,
        recorded_by="patient",
    )
    db_session.add(first)
    db_session.commit()

    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_multiple_family_members_can_share_phone_number(db_session):
    clinic = Clinic(name="Family Clinic")
    db_session.add(clinic)
    db_session.flush()

    parent = Patient(
        clinic_id=clinic.id,
        patient_code="PAT-FAM-1",
        full_name="Sunita Devi",
        age=58,
        sex="F",
        phone="+919800000099",
    )
    child = Patient(
        clinic_id=clinic.id,
        patient_code="PAT-FAM-2",
        full_name="Rohan Kumar",
        age=10,
        sex="M",
        phone="+919800000099",
    )
    db_session.add_all([parent, child])
    db_session.commit()

    assert db_session.query(Patient).filter_by(phone="+919800000099").count() == 2


def test_doctor_register_stores_qualifications_and_clinic_address(client):
    res = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Suresh Nair",
            "email": "suresh@clinic.in",
            "phone": "+919800000055",
            "registration_number": "MCI-44444",
            "clinic_name": "Nair Clinic",
            "qualifications": "MBBS, MD (Medicine)",
            "clinic_address": "12 MG Road, Pune",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    )
    assert res.status_code == 201
    doc = res.json()["doctor"]
    assert doc["qualifications"] == "MBBS, MD (Medicine)"
    assert doc["clinic_address"] == "12 MG Road, Pune"
