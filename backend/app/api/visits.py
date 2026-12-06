from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_clinic_id, get_current_doctor
from app.models import Doctor
from app.schemas import VisitCreateRequest, VisitResponse
from app.services.visit_service import ResourceNotFoundError, create_visit

router = APIRouter(prefix="/api/v1/visits", tags=["visits"])


@router.post("", response_model=VisitResponse, status_code=status.HTTP_201_CREATED)
def create_visit_entry(
    payload: VisitCreateRequest,
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
) -> VisitResponse:
    try:
        visit = create_visit(db, clinic_id=clinic_id, doctor_id=doctor.id, payload=payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return VisitResponse.from_model(visit)
