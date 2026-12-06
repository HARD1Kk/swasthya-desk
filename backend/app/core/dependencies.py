from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.interfaces import FileStorage, MedicineCatalog, SecretHasher, TokenCodec, TokenPayload
from app.core.security import HmacTokenCodec, ScryptSecretHasher, TokenError
from app.models import Doctor, Patient
from app.services.catalog_service import SeedCatalog
from app.services.storage import LocalFileStorage

_bearer = HTTPBearer(auto_error=True)


def get_token_codec() -> TokenCodec:
    return HmacTokenCodec()


def get_secret_hasher() -> SecretHasher:
    return ScryptSecretHasher()


def get_file_storage() -> FileStorage:
    return LocalFileStorage(base_dir="uploads")


def get_medicine_catalog() -> MedicineCatalog:
    return SeedCatalog()


def _decode_role_token(
    credentials: HTTPAuthorizationCredentials,
    expected_role: str,
    codec: TokenCodec,
) -> TokenPayload:
    try:
        payload = codec.decode_token(credentials.credentials)
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    if payload.role != expected_role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Requires {expected_role} role",
        )
    return payload


def get_current_doctor(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    db: Session = Depends(get_db),
    codec: Annotated[TokenCodec, Depends(get_token_codec)] = HmacTokenCodec(),
) -> Doctor:
    payload = _decode_role_token(credentials, "doctor", codec)
    doctor = db.get(Doctor, payload.sub)
    if doctor is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Doctor not found")
    return doctor


def get_current_clinic_id(
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
) -> str:
    """Single shared dependency for clinic-scoping queries across patients, visits, and prescriptions."""
    return doctor.clinic_id


def get_current_patient(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    db: Session = Depends(get_db),
    codec: Annotated[TokenCodec, Depends(get_token_codec)] = HmacTokenCodec(),
) -> Patient:
    payload = _decode_role_token(credentials, "patient", codec)
    patient = db.get(Patient, payload.sub)
    if patient is None or patient.is_deleted:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Patient not found")
    return patient
