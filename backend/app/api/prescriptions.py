from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_clinic_id, get_current_doctor
from app.models import Doctor
from app.schemas import (
    PrescriptionCreateRequest,
    PrescriptionResponse,
    PrescriptionUpdateRequest,
)
from app.services.prescription_service import (
    PrescriptionImmutableError,
    PrescriptionValidationError,
    amend_prescription,
    create_prescription_draft,
    finalize_prescription,
    get_prescription,
    list_visit_prescriptions,
    update_prescription_draft,
)
from app.services.visit_service import ResourceNotFoundError

router = APIRouter(prefix="/api/v1", tags=["prescriptions"])


@router.post("/prescriptions", response_model=PrescriptionResponse, status_code=status.HTTP_201_CREATED)
def create_draft(
    payload: PrescriptionCreateRequest,
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
) -> PrescriptionResponse:
    try:
        rx = create_prescription_draft(db, clinic_id=clinic_id, doctor_id=doctor.id, payload=payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return PrescriptionResponse.from_model(rx)


@router.put("/prescriptions/{prescription_id}", response_model=PrescriptionResponse)
def edit_draft(
    prescription_id: str,
    payload: PrescriptionUpdateRequest,
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
) -> PrescriptionResponse:
    try:
        rx = update_prescription_draft(
            db,
            clinic_id=clinic_id,
            doctor_id=doctor.id,
            prescription_id=prescription_id,
            payload=payload,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PrescriptionImmutableError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return PrescriptionResponse.from_model(rx)


@router.post(
    "/prescriptions/{prescription_id}/finalize",
    response_model=PrescriptionResponse,
)
def finalize(
    prescription_id: str,
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
) -> PrescriptionResponse | JSONResponse:
    try:
        rx = finalize_prescription(
            db,
            clinic_id=clinic_id,
            doctor=doctor,
            prescription_id=prescription_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PrescriptionImmutableError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except PrescriptionValidationError as exc:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": str(exc), "missing_fields": exc.missing_fields},
        )
    return PrescriptionResponse.from_model(rx)


@router.post(
    "/prescriptions/{prescription_id}/amend",
    response_model=PrescriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
def amend(
    prescription_id: str,
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
) -> PrescriptionResponse:
    try:
        rx = amend_prescription(
            db,
            clinic_id=clinic_id,
            doctor_id=doctor.id,
            prescription_id=prescription_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PrescriptionImmutableError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return PrescriptionResponse.from_model(rx)


@router.get("/prescriptions/{prescription_id}", response_model=PrescriptionResponse)
def read_one(
    prescription_id: str,
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
) -> PrescriptionResponse:
    try:
        rx = get_prescription(
            db,
            clinic_id=clinic_id,
            doctor_id=doctor.id,
            prescription_id=prescription_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return PrescriptionResponse.from_model(rx)


@router.get("/visits/{visit_id}/prescriptions", response_model=list[PrescriptionResponse])
def list_for_visit(
    visit_id: str,
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
) -> list[PrescriptionResponse]:
    try:
        versions = list_visit_prescriptions(db, clinic_id=clinic_id, visit_id=visit_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return [PrescriptionResponse.from_model(rx) for rx in versions]
