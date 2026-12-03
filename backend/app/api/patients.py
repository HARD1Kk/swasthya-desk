from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_doctor, get_current_patient
from app.models import Doctor, Patient
from app.schemas import (
    ConsentResponse,
    ConsentUpdateRequest,
    PatientCreateRequest,
    PatientResponse,
)
from app.services.compliance_service import (
    ConsentPurpose,
    list_patient_consents,
    set_consent,
)
from app.services.patient_service import create_patient, search_patients

router = APIRouter(prefix="/api/v1/patients", tags=["patients"])


@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
def create_patient_entry(
    payload: PatientCreateRequest,
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    db: Annotated[Session, Depends(get_db)],
) -> PatientResponse:
    patient = create_patient(db, doctor_id=doctor.id, payload=payload)
    return PatientResponse.from_model(patient)


@router.get("", response_model=list[PatientResponse])
def lookup_patients(
    _doctor: Annotated[Doctor, Depends(get_current_doctor)],
    db: Annotated[Session, Depends(get_db)],
    q: str = Query(default="", max_length=100),
) -> list[PatientResponse]:
    patients = search_patients(db, query=q)
    return [PatientResponse.from_model(p) for p in patients]


@router.get("/me/consents", response_model=list[ConsentResponse])
def get_my_consents(
    patient: Annotated[Patient, Depends(get_current_patient)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ConsentResponse]:
    consents = list_patient_consents(db, patient_id=patient.id)
    return [ConsentResponse.from_model(item) for item in consents]


@router.put("/me/consents/{purpose}", response_model=ConsentResponse)
def update_my_consent(
    purpose: ConsentPurpose,
    payload: ConsentUpdateRequest,
    patient: Annotated[Patient, Depends(get_current_patient)],
    db: Annotated[Session, Depends(get_db)],
) -> ConsentResponse:
    consent = set_consent(
        db,
        patient_id=patient.id,
        purpose=purpose,
        granted=payload.granted,
        recorded_by="patient",
        actor_id=patient.id,
    )
    return ConsentResponse.from_model(consent)
