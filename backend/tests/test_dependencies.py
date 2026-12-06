import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.core.dependencies import get_current_doctor, get_current_patient
from app.models import Clinic, Doctor, Patient
from app.core.security import create_access_token, hash_secret


def test_get_current_doctor_accepts_doctor_and_rejects_patient(db_session):
    clinic = Clinic(name="Care Clinic")
    db_session.add(clinic)
    db_session.flush()

    doc = Doctor(
        clinic_id=clinic.id,
        full_name="Dr. Meera Nair",
        email="meera@clinic.in",
        phone="+919800000001",
        registration_number="MCI-12345",
        clinic_name="Care Clinic",
        password_hash=hash_secret("pass123"),
    )
    db_session.add(doc)
    db_session.commit()

    doc_creds = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=create_access_token(subject=doc.id, role="doctor"),
    )
    assert get_current_doctor(credentials=doc_creds, db=db_session).id == doc.id

    pat_creds = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=create_access_token(subject=doc.id, role="patient"),
    )
    with pytest.raises(HTTPException) as exc:
        get_current_doctor(credentials=pat_creds, db=db_session)
    assert exc.value.status_code == 403


def test_get_current_patient_rejects_deleted_patient(db_session):
    clinic = Clinic(name="Care Clinic")
    db_session.add(clinic)
    db_session.flush()

    pat = Patient(
        clinic_id=clinic.id,
        patient_code="PAT-002",
        full_name="Ravi Verma",
        age=42,
        sex="M",
        phone="+919800000002",
        is_deleted=True,
    )
    db_session.add(pat)
    db_session.commit()

    creds = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=create_access_token(subject=pat.id, role="patient"),
    )
    with pytest.raises(HTTPException) as exc:
        get_current_patient(credentials=creds, db=db_session)
    assert exc.value.status_code == 401
