from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import (
    get_current_clinic_id,
    get_current_doctor,
    get_current_patient,
)
from app.models import Doctor, Patient
from app.schemas import (
    ConsentEventResponse,
    ConsentResponse,
    ConsentUpdateRequest,
    PatientCreateRequest,
    PatientResponse,
)
from app.services.compliance_service import (
    ConsentPurpose,
    list_consent_history,
    list_patient_consents,
    set_consent,
)
from app.services.patient_service import (
    anonymize_patient,
    create_patient,
    get_clinic_patient,
    search_patients,
)
from app.services.visit_service import ResourceNotFoundError

router = APIRouter(prefix="/api/v1/patients", tags=["patients"])


@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
def create_patient_entry(
    payload: PatientCreateRequest,
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
) -> PatientResponse:
    patient = create_patient(db, clinic_id=clinic_id, doctor_id=doctor.id, payload=payload)
    return PatientResponse.from_model(patient)


@router.get("", response_model=list[PatientResponse])
def lookup_patients(
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
    q: str = Query(default="", max_length=100),
) -> list[PatientResponse]:
    patients = search_patients(db, clinic_id=clinic_id, query=q)
    return [PatientResponse.from_model(p) for p in patients]


@router.get("/me", response_model=PatientResponse)
def get_my_profile(
    patient: Annotated[Patient, Depends(get_current_patient)],
) -> PatientResponse:
    return PatientResponse.from_model(patient)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_profile(
    patient: Annotated[Patient, Depends(get_current_patient)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    anonymize_patient(db, patient=patient)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me/consents", response_model=list[ConsentResponse])
def get_my_consents(
    patient: Annotated[Patient, Depends(get_current_patient)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ConsentResponse]:
    consents = list_patient_consents(db, patient_id=patient.id)
    return [ConsentResponse.from_model(item) for item in consents]


@router.get("/me/consents/history", response_model=list[ConsentEventResponse])
def get_my_consent_history(
    patient: Annotated[Patient, Depends(get_current_patient)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ConsentEventResponse]:
    events = list_consent_history(db, patient_id=patient.id)
    return [ConsentEventResponse.from_model(event) for event in events]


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
        clinic_id=patient.clinic_id,
        purpose=purpose,
        granted=payload.granted,
        recorded_by="patient",
        actor_id=patient.id,
        consent_version=payload.consent_version,
        channel=payload.channel,
    )
    return ConsentResponse.from_model(consent)


@router.put("/{patient_id}/consents/{purpose}", response_model=ConsentResponse)
def doctor_record_consent(
    patient_id: str,
    purpose: ConsentPurpose,
    payload: ConsentUpdateRequest,
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
) -> ConsentResponse:
    try:
        patient = get_clinic_patient(db, clinic_id=clinic_id, patient_id=patient_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    consent = set_consent(
        db,
        patient_id=patient.id,
        clinic_id=clinic_id,
        purpose=purpose,
        granted=payload.granted,
        recorded_by="doctor",
        actor_id=doctor.id,
        consent_version=payload.consent_version,
        channel=payload.channel,
    )
    return ConsentResponse.from_model(consent)
