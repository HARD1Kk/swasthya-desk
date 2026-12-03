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
    doctor_id: str,
    payload: PatientCreateRequest,
) -> Patient:
    """Create a new patient entry (supports shared family phone numbers) and log R7 audit."""
    patient = Patient(
        patient_code=_generate_patient_code(),
        full_name=payload.full_name,
        age=payload.age,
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
        details={"patient_code": patient.patient_code},
    )
    db.commit()
    db.refresh(patient)
    logger.info("Created patient_id=%s code=%s by doctor_id=%s", patient.id, patient.patient_code, doctor_id)
    return patient


def search_patients(db: Session, *, query: str) -> list[Patient]:
    """Search active patients by phone, full_name, or patient_code."""
    stmt = select(Patient).where(Patient.is_deleted.is_(False))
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
