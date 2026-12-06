from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import (
    get_current_doctor,
    get_file_storage,
    get_secret_hasher,
    get_token_codec,
)
from app.interfaces import FileStorage, SecretHasher, TokenCodec
from app.models import Doctor
from app.schemas import (
    DoctorAuthResponse,
    DoctorLoginRequest,
    DoctorProfileResponse,
    DoctorRegisterRequest,
)
from app.services.doctor_service import (
    DuplicateEmailError,
    InvalidCredentialsError,
    InvalidInviteCodeError,
    InvalidSignatureFileError,
    authenticate_doctor,
    register_doctor,
    upload_doctor_signature,
)

router = APIRouter(prefix="/api/v1/doctors", tags=["doctors"])


@router.post("/register", response_model=DoctorAuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: DoctorRegisterRequest,
    db: Annotated[Session, Depends(get_db)],
    hasher: Annotated[SecretHasher, Depends(get_secret_hasher)],
    codec: Annotated[TokenCodec, Depends(get_token_codec)],
) -> DoctorAuthResponse:
    try:
        doctor, token = register_doctor(db, payload=payload, hasher=hasher, codec=codec)
    except InvalidInviteCodeError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except DuplicateEmailError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return DoctorAuthResponse(
        access_token=token,
        doctor=DoctorProfileResponse.from_model(doctor),
    )


@router.post("/login", response_model=DoctorAuthResponse)
def login(
    payload: DoctorLoginRequest,
    db: Annotated[Session, Depends(get_db)],
    hasher: Annotated[SecretHasher, Depends(get_secret_hasher)],
    codec: Annotated[TokenCodec, Depends(get_token_codec)],
) -> DoctorAuthResponse:
    try:
        doctor, token = authenticate_doctor(
            db,
            email=payload.email,
            password=payload.password,
            hasher=hasher,
            codec=codec,
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    return DoctorAuthResponse(
        access_token=token,
        doctor=DoctorProfileResponse.from_model(doctor),
    )


@router.get("/me", response_model=DoctorProfileResponse)
def me(doctor: Annotated[Doctor, Depends(get_current_doctor)]) -> DoctorProfileResponse:
    return DoctorProfileResponse.from_model(doctor)


@router.put("/me/signature", response_model=DoctorProfileResponse)
def upload_signature(
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[FileStorage, Depends(get_file_storage)],
    file: UploadFile = File(...),
) -> DoctorProfileResponse:
    try:
        file_bytes = file.file.read()
        updated = upload_doctor_signature(
            db,
            doctor=doctor,
            file_bytes=file_bytes,
            content_type=file.content_type,
            storage=storage,
        )
    except InvalidSignatureFileError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return DoctorProfileResponse.from_model(updated)
