import logging
from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.models import Consent, ConsentEvent, Patient

logger = logging.getLogger(__name__)


class ConsentPurpose(StrEnum):
    CARE_RECORDS = "care_records"
    WHATSAPP_SHARE = "whatsapp_share"
    AI_REPORT_EXPLANATION = "ai_report_explanation"
    CARE_PLAN_LOYALTY = "care_plan_loyalty"


class ConsentRequiredError(PermissionError):
    """Raised when an operation requires patient consent that is missing or withdrawn."""


def set_consent(
    db: Session,
    *,
    patient_id: str,
    purpose: ConsentPurpose,
    granted: bool,
    recorded_by: str,
    actor_id: str | None = None,
    clinic_id: str | None = None,
    consent_version: str = "dpdp-v1",
    channel: str = "patient_portal",
) -> Consent:
    """Update current consent state, append immutable ConsentEvent, and log R7 audit."""
    now = datetime.now(timezone.utc)
    if clinic_id is None:
        patient = db.get(Patient, patient_id)
        if patient is None:
            raise LookupError("Patient not found")
        clinic_id = patient.clinic_id

    consent = db.scalar(
        select(Consent).where(
            Consent.patient_id == patient_id,
            Consent.purpose == purpose.value,
        )
    )
    if consent is None:
        consent = Consent(
            patient_id=patient_id,
            purpose=purpose.value,
            granted=granted,
            granted_at=now if granted else None,
            withdrawn_at=None if granted else now,
            recorded_by=recorded_by,
        )
        db.add(consent)
    else:
        consent.granted = granted
        consent.recorded_by = recorded_by
        if granted:
            consent.granted_at = now
            consent.withdrawn_at = None
        else:
            consent.withdrawn_at = now

    event = ConsentEvent(
        clinic_id=clinic_id,
        patient_id=patient_id,
        purpose=purpose.value,
        granted=granted,
        consent_version=consent_version,
        channel=channel,
        recorded_by=recorded_by,
        actor_id=actor_id,
    )
    db.add(event)
    db.flush()

    record_audit(
        db,
        actor_type=recorded_by,
        actor_id=actor_id,
        patient_id=patient_id,
        action="consent.granted" if granted else "consent.withdrawn",
        resource_type="consent",
        resource_id=consent.id,
        details={"purpose": purpose.value, "consent_version": consent_version, "channel": channel},
    )
    db.commit()
    db.refresh(consent)
    logger.info("Consent updated patient_id=%s purpose=%s granted=%s", patient_id, purpose.value, granted)
    return consent


def has_consent(db: Session, *, patient_id: str, purpose: ConsentPurpose) -> bool:
    """Return True if the patient currently has granted consent for the purpose."""
    consent = db.scalar(
        select(Consent).where(
            Consent.patient_id == patient_id,
            Consent.purpose == purpose.value,
        )
    )
    return bool(consent and consent.granted)


def require_consent(db: Session, *, patient_id: str, purpose: ConsentPurpose) -> None:
    """Ensure consent is granted, otherwise raise ConsentRequiredError."""
    if not has_consent(db, patient_id=patient_id, purpose=purpose):
        logger.warning("Blocked action due to missing consent patient_id=%s purpose=%s", patient_id, purpose.value)
        raise ConsentRequiredError(f"Patient consent required for '{purpose.value}'")


def list_patient_consents(db: Session, *, patient_id: str) -> list[Consent]:
    """Return all recorded per-purpose consents for a patient."""
    return list(
        db.scalars(
            select(Consent).where(Consent.patient_id == patient_id).order_by(Consent.purpose.asc())
        ).all()
    )


def list_consent_history(db: Session, *, patient_id: str) -> list[ConsentEvent]:
    """Return append-only consent event history for a patient."""
    return list(
        db.scalars(
            select(ConsentEvent)
            .where(ConsentEvent.patient_id == patient_id)
            .order_by(ConsentEvent.created_at.asc())
        ).all()
    )
