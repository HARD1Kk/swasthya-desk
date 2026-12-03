from sqlalchemy.orm import Session

from app.models import AuditLog


def record_audit(
    db: Session,
    *,
    actor_type: str,
    action: str,
    resource_type: str,
    actor_id: str | None = None,
    patient_id: str | None = None,
    resource_id: str | None = None,
    details: dict | None = None,
) -> AuditLog:
    """Append an immutable R7 audit log entry."""
    entry = AuditLog(
        actor_type=actor_type,
        actor_id=actor_id,
        patient_id=patient_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
    )
    db.add(entry)
    return entry
