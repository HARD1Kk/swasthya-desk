import logging
import secrets

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.models import Patient
from app.schemas import PatientCreateRequest

logger = logging.getLogger(__name__)


def _generate_patient_code() -> str:
    return f"PAT-{secrets.token_hex(3).upper()}"


def create_patient(
    db: Session,
    *,
    clinic_id: str,
    doctor_id: str,
    payload: PatientCreateRequest,
) -> Patient:
    """Create a clinic-scoped patient entry (supports shared family phones) and log R7 audit."""
    patient = Patient(
        clinic_id=clinic_id,
        patient_code=_generate_patient_code(),
        full_name=payload.full_name,
        age=payload.age,
        date_of_birth=payload.date_of_birth,
        sex=payload.sex,
        phone=payload.phone,
        email=payload.email.lower() if payload.email else None,
    )
    db.add(patient)
    db.flush()

    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor_id,
        patient_id=patient.id,
        action="patient.created",
        resource_type="patient",
        resource_id=patient.id,
        details={"clinic_id": clinic_id},
    )
    db.commit()
    db.refresh(patient)
    logger.info(
        "Created patient_id=%s clinic_id=%s doctor_id=%s",
        patient.id,
        clinic_id,
        doctor_id,
    )
    return patient


def search_patients(db: Session, *, clinic_id: str, query: str) -> list[Patient]:
    """Search active patients within a single clinic by phone, full_name, or patient_code."""
    stmt = select(Patient).where(
        Patient.clinic_id == clinic_id,
        Patient.is_deleted.is_(False),
    )
    term = query.strip()
    if term:
        pattern = f"%{term}%"
        stmt = stmt.where(
            or_(
                Patient.phone.ilike(pattern),
                Patient.full_name.ilike(pattern),
                Patient.patient_code.ilike(pattern),
            )
        )
    stmt = stmt.order_by(Patient.created_at.desc()).limit(25)
    return list(db.scalars(stmt).all())


def get_clinic_patient(db: Session, *, clinic_id: str, patient_id: str) -> Patient:
    """Fetch an active patient scoped to clinic_id, or raise ResourceNotFoundError."""
    from app.services.visit_service import ResourceNotFoundError

    patient = db.scalar(
        select(Patient).where(
            Patient.id == patient_id,
            Patient.clinic_id == clinic_id,
            Patient.is_deleted.is_(False),
        )
    )
    if patient is None:
        raise ResourceNotFoundError("Patient not found")
    return patient


def anonymize_patient(db: Session, *, patient: Patient) -> None:
    """Anonymize patient PII (R7 DPDP erasure) while preserving anonymized clinical/audit records."""
    patient.full_name = "Deleted Patient"
    patient.phone = "deleted"
    patient.email = None
    patient.date_of_birth = None
    patient.is_deleted = True

    record_audit(
        db,
        actor_type="patient",
        actor_id=patient.id,
        patient_id=patient.id,
        action="patient.anonymized",
        resource_type="patient",
        resource_id=patient.id,
        details={"clinic_id": patient.clinic_id},
    )
    db.commit()
    logger.info("Anonymized patient_id=%s clinic_id=%s", patient.id, patient.clinic_id)
