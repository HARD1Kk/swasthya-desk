from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

_NonEmpty2 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
_NonEmptyEmail = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=255)]
_NonEmptyPhone = Annotated[str, StringConstraints(strip_whitespace=True, min_length=7, max_length=30)]


class DoctorRegisterRequest(BaseModel):
    full_name: _NonEmpty2
    email: _NonEmptyEmail
    phone: _NonEmptyPhone
    registration_number: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
    clinic_name: _NonEmpty2
    qualifications: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    clinic_address: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    specialty: Annotated[str, StringConstraints(strip_whitespace=True, max_length=150)] | None = None
    password: str = Field(min_length=6, max_length=128)


class DoctorLoginRequest(BaseModel):
    email: _NonEmptyEmail
    password: str = Field(min_length=1, max_length=128)


class DoctorProfileResponse(BaseModel):
    id: str
    full_name: str
    email: str
    phone: str
    registration_number: str
    clinic_name: str
    qualifications: str | None
    clinic_address: str | None
    specialty: str | None
    has_signature: bool

    @classmethod
    def from_model(cls, doctor) -> "DoctorProfileResponse":
        return cls(
            id=doctor.id,
            full_name=doctor.full_name,
            email=doctor.email,
            phone=doctor.phone,
            registration_number=doctor.registration_number,
            clinic_name=doctor.clinic_name,
            qualifications=doctor.qualifications,
            clinic_address=doctor.clinic_address,
            specialty=doctor.specialty,
            has_signature=bool(doctor.signature_url),
        )


class DoctorAuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    doctor: DoctorProfileResponse


class ConsentUpdateRequest(BaseModel):
    granted: bool


class ConsentResponse(BaseModel):
    purpose: str
    granted: bool
    granted_at: datetime | None
    withdrawn_at: datetime | None
    recorded_by: str

    @classmethod
    def from_model(cls, consent) -> "ConsentResponse":
        return cls(
            purpose=consent.purpose,
            granted=consent.granted,
            granted_at=consent.granted_at,
            withdrawn_at=consent.withdrawn_at,
            recorded_by=consent.recorded_by,
        )


class PatientCreateRequest(BaseModel):
    full_name: _NonEmpty2
    age: int = Field(ge=0, le=130)
    sex: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
    phone: _NonEmptyPhone
    email: _NonEmptyEmail | None = None


class PatientResponse(BaseModel):
    id: str
    patient_code: str
    full_name: str
    age: int
    sex: str
    phone: str
    email: str | None
    created_at: datetime

    @classmethod
    def from_model(cls, patient) -> "PatientResponse":
        return cls(
            id=patient.id,
            patient_code=patient.patient_code,
            full_name=patient.full_name,
            age=patient.age,
            sex=patient.sex,
            phone=patient.phone,
            email=patient.email,
            created_at=patient.created_at,
        )
