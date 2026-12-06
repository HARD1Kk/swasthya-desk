import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.models import Patient, Visit
from app.schemas import VisitCreateRequest

logger = logging.getLogger(__name__)


class ResourceNotFoundError(LookupError):
    """Raised when a clinic-scoped resource does not exist or belongs to another clinic."""


def create_visit(
    db: Session,
    *,
    clinic_id: str,
    doctor_id: str,
    payload: VisitCreateRequest,
) -> Visit:
    """Create a visit record only (no care plan, tests, or loyalty) scoped by clinic_id."""
    patient = db.scalar(
        select(Patient).where(
            Patient.id == payload.patient_id,
            Patient.clinic_id == clinic_id,
            Patient.is_deleted.is_(False),
        )
    )
    if patient is None:
        raise ResourceNotFoundError("Patient not found")

    visit = Visit(
        clinic_id=clinic_id,
        doctor_id=doctor_id,
        patient_id=patient.id,
        visit_date=payload.visit_date or datetime.now(timezone.utc),
        status=payload.status,
        chief_complaint=payload.chief_complaint,
        diagnosis=payload.diagnosis,
        clinical_notes=payload.clinical_notes,
        follow_up_date=payload.follow_up_date,
    )
    db.add(visit)
    db.flush()

    present_fields = [
        name
        for name, val in (
            ("chief_complaint", payload.chief_complaint),
            ("diagnosis", payload.diagnosis),
            ("clinical_notes", payload.clinical_notes),
            ("follow_up_date", payload.follow_up_date),
        )
        if val is not None
    ]
    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor_id,
        patient_id=patient.id,
        action="visit.created",
        resource_type="visit",
        resource_id=visit.id,
        details={"clinic_id": clinic_id, "fields": present_fields},
    )
    db.commit()
    db.refresh(visit)
    logger.info("Created visit_id=%s clinic_id=%s patient_id=%s", visit.id, clinic_id, patient.id)
    return visit
