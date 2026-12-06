import logging
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.audit import record_audit
from app.models import Doctor, Patient, Prescription, PrescriptionItem, Visit
from app.schemas import (
    PrescriptionCreateRequest,
    PrescriptionItemInput,
    PrescriptionUpdateRequest,
)
from app.services.visit_service import ResourceNotFoundError

logger = logging.getLogger(__name__)


class PrescriptionImmutableError(ValueError):
    """Raised when attempting to edit a finalized or superseded prescription."""


class PrescriptionValidationError(ValueError):
    """Raised when finalization fails due to missing mandatory clinical/R2 fields."""

    def __init__(self, missing_fields: list[str]) -> None:
        self.missing_fields = missing_fields
        super().__init__("Missing required fields for finalization")


def _get_clinic_visit(db: Session, *, visit_id: str, clinic_id: str) -> Visit:
    visit = db.scalar(
        select(Visit).where(Visit.id == visit_id, Visit.clinic_id == clinic_id)
    )
    if visit is None:
        raise ResourceNotFoundError("Visit not found")
    return visit


def _get_clinic_prescription(db: Session, *, prescription_id: str, clinic_id: str) -> Prescription:
    rx = db.scalar(
        select(Prescription)
        .options(selectinload(Prescription.items))
        .where(Prescription.id == prescription_id, Prescription.clinic_id == clinic_id)
    )
    if rx is None:
        raise ResourceNotFoundError("Prescription not found")
    return rx


def _apply_items(rx: Prescription, items: list[PrescriptionItemInput]) -> None:
    rx.items.clear()
    for item in items:
        rx.items.append(
            PrescriptionItem(
                generic_name=item.generic_name,
                brand_name=item.brand_name,
                dosage=item.dosage,
                frequency=item.frequency,
                duration=item.duration,
                route=item.route,
                notes=item.notes,
            )
        )


def _next_version(db: Session, *, visit_id: str) -> int:
    current_max = db.scalar(
        select(func.max(Prescription.version)).where(Prescription.visit_id == visit_id)
    )
    return (current_max or 0) + 1


def create_prescription_draft(
    db: Session,
    *,
    clinic_id: str,
    doctor_id: str,
    payload: PrescriptionCreateRequest,
) -> Prescription:
    """Create a draft prescription (versioned per visit) and record R7 audit."""
    visit = _get_clinic_visit(db, visit_id=payload.visit_id, clinic_id=clinic_id)
    rx = Prescription(
        clinic_id=clinic_id,
        visit_id=visit.id,
        doctor_id=doctor_id,
        patient_id=visit.patient_id,
        version=_next_version(db, visit_id=visit.id),
        status="draft",
        instructions=payload.instructions,
    )
    _apply_items(rx, payload.items)
    db.add(rx)
    db.flush()

    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor_id,
        patient_id=visit.patient_id,
        action="prescription.created",
        resource_type="prescription",
        resource_id=rx.id,
        details={"clinic_id": clinic_id, "visit_id": visit.id, "version": rx.version},
    )
    db.commit()
    db.refresh(rx)
    return rx


def update_prescription_draft(
    db: Session,
    *,
    clinic_id: str,
    doctor_id: str,
    prescription_id: str,
    payload: PrescriptionUpdateRequest,
) -> Prescription:
    """Edit a draft prescription; rejects final or superseded versions with 409."""
    rx = _get_clinic_prescription(db, prescription_id=prescription_id, clinic_id=clinic_id)
    if rx.status != "draft":
        raise PrescriptionImmutableError("Finalized prescriptions cannot be edited")

    rx.instructions = payload.instructions
    _apply_items(rx, payload.items)
    db.flush()

    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor_id,
        patient_id=rx.patient_id,
        action="prescription.updated",
        resource_type="prescription",
        resource_id=rx.id,
        details={"clinic_id": clinic_id, "visit_id": rx.visit_id, "version": rx.version},
    )
    db.commit()
    db.refresh(rx)
    return rx


def _resolve_patient_age(patient: Patient) -> int | None:
    """Use stored age, or compute from date_of_birth when age is omitted."""
    if patient.age is not None:
        return patient.age
    if patient.date_of_birth is None:
        return None
    today = date.today()
    dob = patient.date_of_birth
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def _collect_missing_fields(rx: Prescription, doctor: Doctor, visit: Visit, patient: Patient) -> list[str]:
    missing: list[str] = []
    if not (doctor.registration_number and doctor.registration_number.strip()):
        missing.append("doctor.registration_number")
    if not (doctor.qualifications and doctor.qualifications.strip()):
        missing.append("doctor.qualifications")
    if not (doctor.clinic_address and doctor.clinic_address.strip()):
        missing.append("doctor.clinic_address")
    if not (doctor.signature_url and doctor.signature_url.strip()):
        missing.append("doctor.signature_url")
    if not (visit.diagnosis and visit.diagnosis.strip()):
        missing.append("visit.diagnosis")
    if _resolve_patient_age(patient) is None:
        missing.append("patient.age")
    if not rx.items:
        missing.append("items")
    else:
        for idx, item in enumerate(rx.items):
            for field_name in ("generic_name", "dosage", "frequency", "duration"):
                val = getattr(item, field_name)
                if not (val and str(val).strip()):
                    missing.append(f"items[{idx}].{field_name}")
    return missing


def finalize_prescription(
    db: Session,
    *,
    clinic_id: str,
    doctor: Doctor,
    prescription_id: str,
) -> Prescription:
    """Validate mandatory R2 fields, snapshot doctor & patient data, and finalize."""
    rx = _get_clinic_prescription(db, prescription_id=prescription_id, clinic_id=clinic_id)
    if rx.status != "draft":
        raise PrescriptionImmutableError("Only draft prescriptions can be finalized")

    visit = _get_clinic_visit(db, visit_id=rx.visit_id, clinic_id=clinic_id)
    patient = db.scalar(
        select(Patient).where(Patient.id == rx.patient_id, Patient.clinic_id == clinic_id)
    )
    if patient is None:
        raise ResourceNotFoundError("Patient not found")

    missing = _collect_missing_fields(rx, doctor, visit, patient)
    if missing:
        raise PrescriptionValidationError(missing)

    rx.doctor_name = doctor.full_name
    rx.doctor_qualifications = doctor.qualifications
    rx.doctor_reg_number = doctor.registration_number
    rx.clinic_address = doctor.clinic_address
    rx.signature_url = doctor.signature_url
    rx.patient_name = patient.full_name
    rx.patient_age = _resolve_patient_age(patient)
    rx.patient_sex = patient.sex
    rx.status = "final"
    rx.finalized_at = datetime.now(timezone.utc)
    visit.status = "completed"

    db.flush()
    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor.id,
        patient_id=rx.patient_id,
        action="prescription.finalized",
        resource_type="prescription",
        resource_id=rx.id,
        details={"clinic_id": clinic_id, "visit_id": visit.id, "version": rx.version},
    )
    db.commit()
    db.refresh(rx)
    logger.info("Finalized prescription_id=%s version=%d clinic_id=%s", rx.id, rx.version, clinic_id)
    return rx


def amend_prescription(
    db: Session,
    *,
    clinic_id: str,
    doctor_id: str,
    prescription_id: str,
) -> Prescription:
    """Create a new draft version copied from a final prescription, marking the previous superseded."""
    prev = _get_clinic_prescription(db, prescription_id=prescription_id, clinic_id=clinic_id)
    if prev.status != "final":
        raise PrescriptionImmutableError("Only finalized prescriptions can be amended")

    prev.status = "superseded"
    new_rx = Prescription(
        clinic_id=clinic_id,
        visit_id=prev.visit_id,
        doctor_id=doctor_id,
        patient_id=prev.patient_id,
        version=_next_version(db, visit_id=prev.visit_id),
        status="draft",
        instructions=prev.instructions,
    )
    for item in prev.items:
        new_rx.items.append(
            PrescriptionItem(
                generic_name=item.generic_name,
                brand_name=item.brand_name,
                dosage=item.dosage,
                frequency=item.frequency,
                duration=item.duration,
                route=item.route,
                notes=item.notes,
            )
        )
    db.add(new_rx)
    db.flush()

    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor_id,
        patient_id=prev.patient_id,
        action="prescription.amended",
        resource_type="prescription",
        resource_id=new_rx.id,
        details={
            "clinic_id": clinic_id,
            "visit_id": prev.visit_id,
            "previous_prescription_id": prev.id,
            "version": new_rx.version,
        },
    )
    db.commit()
    db.refresh(new_rx)
    return new_rx


def get_prescription(
    db: Session,
    *,
    clinic_id: str,
    doctor_id: str,
    prescription_id: str,
) -> Prescription:
    """Fetch a clinic-scoped prescription; audits reads of finalized/superseded versions."""
    rx = _get_clinic_prescription(db, prescription_id=prescription_id, clinic_id=clinic_id)
    if rx.status in ("final", "superseded"):
        record_audit(
            db,
            actor_type="doctor",
            actor_id=doctor_id,
            patient_id=rx.patient_id,
            action="prescription.read",
            resource_type="prescription",
            resource_id=rx.id,
            details={"clinic_id": clinic_id, "visit_id": rx.visit_id, "version": rx.version},
        )
        db.commit()
    return rx


def list_visit_prescriptions(
    db: Session,
    *,
    clinic_id: str,
    visit_id: str,
) -> list[Prescription]:
    """List all prescription versions for a clinic-scoped visit."""
    _get_clinic_visit(db, visit_id=visit_id, clinic_id=clinic_id)
    return list(
        db.scalars(
            select(Prescription)
            .options(selectinload(Prescription.items))
            .where(Prescription.visit_id == visit_id, Prescription.clinic_id == clinic_id)
            .order_by(Prescription.version.asc())
        ).all()
    )
