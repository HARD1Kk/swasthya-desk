import hmac
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import settings
from app.interfaces import FileStorage, SecretHasher, TokenCodec
from app.models import Clinic, Doctor
from app.schemas import DoctorRegisterRequest

logger = logging.getLogger(__name__)


class InvalidInviteCodeError(PermissionError):
    """Raised when doctor registration invite code is missing or invalid."""

_ALLOWED_SIGNATURE_TYPES: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}
_MAX_SIGNATURE_BYTES = 2 * 1024 * 1024  # 2 MB


class InvalidSignatureFileError(ValueError):
    """Raised when an uploaded signature image is unsupported or too large."""


class DuplicateEmailError(ValueError):
    """Raised when registering a doctor with an already-used email."""


class InvalidCredentialsError(ValueError):
    """Raised when doctor email or password is invalid."""


def register_doctor(
    db: Session,
    *,
    payload: DoctorRegisterRequest,
    hasher: SecretHasher,
    codec: TokenCodec,
) -> tuple[Doctor, str]:
    """Create a new doctor account, record R7 audit event, and issue a token."""
    if not settings.pilot_invite_code or not hmac.compare_digest(
        payload.invite_code, settings.pilot_invite_code
    ):
        logger.warning("Rejected doctor registration with invalid invite code")
        raise InvalidInviteCodeError("Invalid pilot invite code")

    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(Doctor).where(Doctor.email == normalized_email))
    if existing is not None:
        logger.warning("Duplicate doctor registration attempt for email=%s", normalized_email)
        raise DuplicateEmailError("A doctor with this email already exists")

    clinic = Clinic(name=payload.clinic_name, address=payload.clinic_address)
    db.add(clinic)
    db.flush()

    doctor = Doctor(
        clinic_id=clinic.id,
        full_name=payload.full_name,
        email=normalized_email,
        phone=payload.phone,
        registration_number=payload.registration_number,
        clinic_name=payload.clinic_name,
        qualifications=payload.qualifications,
        clinic_address=payload.clinic_address,
        specialty=payload.specialty,
        password_hash=hasher.hash(payload.password),
    )
    db.add(doctor)
    db.flush()

    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor.id,
        action="doctor.registered",
        resource_type="doctor",
        resource_id=doctor.id,
    )
    db.commit()
    db.refresh(doctor)

    token = codec.create_token(subject=doctor.id, role="doctor")
    return doctor, token


def upload_doctor_signature(
    db: Session,
    *,
    doctor: Doctor,
    file_bytes: bytes,
    content_type: str | None,
    storage: FileStorage,
) -> Doctor:
    """Validate and store a doctor's scanned signature for R2 prescriptions."""
    normalized_type = (content_type or "").split(";")[0].strip().lower()
    ext = _ALLOWED_SIGNATURE_TYPES.get(normalized_type)
    if ext is None:
        logger.warning("Rejected signature upload for doctor_id=%s content_type=%s", doctor.id, content_type)
        raise InvalidSignatureFileError("Signature must be a PNG, JPEG, or WEBP image")
    if not file_bytes or len(file_bytes) > _MAX_SIGNATURE_BYTES:
        logger.warning("Rejected oversized/empty signature for doctor_id=%s size=%d", doctor.id, len(file_bytes))
        raise InvalidSignatureFileError("Signature file must be between 1 byte and 2 MB")

    stored_path = storage.save(
        file_bytes=file_bytes,
        destination_name=f"signatures/{doctor.id}{ext}",
    )
    doctor.signature_url = stored_path

    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor.id,
        action="doctor.signature_uploaded",
        resource_type="doctor",
        resource_id=doctor.id,
        details={"content_type": content_type, "path": stored_path},
    )
    db.commit()
    db.refresh(doctor)
    return doctor


def authenticate_doctor(
    db: Session,
    *,
    email: str,
    password: str,
    hasher: SecretHasher,
    codec: TokenCodec,
) -> tuple[Doctor, str]:
    """Verify doctor credentials, record R7 audit event, and issue a token."""
    doctor = db.scalar(select(Doctor).where(Doctor.email == email.strip().lower()))
    if doctor is None or not hasher.verify(password, doctor.password_hash):
        logger.warning("Failed doctor login attempt for email=%s", email.strip().lower())
        raise InvalidCredentialsError("Invalid email or password")

    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor.id,
        action="doctor.logged_in",
        resource_type="doctor",
        resource_id=doctor.id,
    )
    db.commit()

    token = codec.create_token(subject=doctor.id, role="doctor")
    return doctor, token


def upload_doctor_signature(
    db: Session,
    *,
    doctor: Doctor,
    file_bytes: bytes,
    content_type: str | None,
    storage: FileStorage,
) -> Doctor:
    """Validate and store a doctor's scanned signature for R2 prescriptions."""
    normalized_type = (content_type or "").split(";")[0].strip().lower()
    ext = _ALLOWED_SIGNATURE_TYPES.get(normalized_type)
    if ext is None:
        logger.warning("Rejected signature upload for doctor_id=%s content_type=%s", doctor.id, content_type)
        raise InvalidSignatureFileError("Signature must be a PNG, JPEG, or WEBP image")
    if not file_bytes or len(file_bytes) > _MAX_SIGNATURE_BYTES:
        logger.warning("Rejected oversized/empty signature for doctor_id=%s size=%d", doctor.id, len(file_bytes))
        raise InvalidSignatureFileError("Signature file must be between 1 byte and 2 MB")

    stored_path = storage.save(
        file_bytes=file_bytes,
        destination_name=f"signatures/{doctor.id}{ext}",
    )
    doctor.signature_url = stored_path

    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor.id,
        action="doctor.signature_uploaded",
        resource_type="doctor",
        resource_id=doctor.id,
        details={"content_type": content_type, "path": stored_path},
    )
    db.commit()
    db.refresh(doctor)
    return doctor
