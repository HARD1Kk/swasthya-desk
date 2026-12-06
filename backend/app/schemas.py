from datetime import date, datetime
from typing import Annotated, Literal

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
    invite_code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class DoctorLoginRequest(BaseModel):
    email: _NonEmptyEmail
    password: str = Field(min_length=1, max_length=128)


class DoctorProfileResponse(BaseModel):
    id: str
    clinic_id: str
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
            clinic_id=doctor.clinic_id,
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
    consent_version: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] = "dpdp-v1"
    channel: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] = "patient_portal"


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


class ConsentEventResponse(BaseModel):
    id: str
    purpose: str
    granted: bool
    consent_version: str
    channel: str
    recorded_by: str
    created_at: datetime

    @classmethod
    def from_model(cls, event) -> "ConsentEventResponse":
        return cls(
            id=event.id,
            purpose=event.purpose,
            granted=event.granted,
            consent_version=event.consent_version,
            channel=event.channel,
            recorded_by=event.recorded_by,
            created_at=event.created_at,
        )


class PatientCreateRequest(BaseModel):
    full_name: _NonEmpty2
    age: int | None = Field(default=None, ge=0, le=130)
    date_of_birth: date | None = None
    sex: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
    phone: _NonEmptyPhone
    email: _NonEmptyEmail | None = None


class PatientResponse(BaseModel):
    id: str
    clinic_id: str
    patient_code: str
    full_name: str
    age: int | None
    date_of_birth: date | None
    sex: str
    phone: str
    email: str | None
    created_at: datetime

    @classmethod
    def from_model(cls, patient) -> "PatientResponse":
        return cls(
            id=patient.id,
            clinic_id=patient.clinic_id,
            patient_code=patient.patient_code,
            full_name=patient.full_name,
            age=patient.age,
            date_of_birth=patient.date_of_birth,
            sex=patient.sex,
            phone=patient.phone,
            email=patient.email,
            created_at=patient.created_at,
        )


VisitStatus = Literal["booked", "arrived", "completed"]


class VisitCreateRequest(BaseModel):
    patient_id: str = Field(min_length=1, max_length=36)
    visit_date: datetime | None = None
    status: VisitStatus = "arrived"
    chief_complaint: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    diagnosis: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    clinical_notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)] | None = None
    follow_up_date: date | None = None


class VisitResponse(BaseModel):
    id: str
    clinic_id: str
    doctor_id: str
    patient_id: str
    visit_date: datetime
    status: str
    chief_complaint: str
    diagnosis: str | None
    clinical_notes: str | None
    follow_up_date: date | None
    created_at: datetime

    @classmethod
    def from_model(cls, visit) -> "VisitResponse":
        return cls(
            id=visit.id,
            clinic_id=visit.clinic_id,
            doctor_id=visit.doctor_id,
            patient_id=visit.patient_id,
            visit_date=visit.visit_date,
            status=visit.status,
            chief_complaint=visit.chief_complaint,
            diagnosis=visit.diagnosis,
            clinical_notes=visit.clinical_notes,
            follow_up_date=visit.follow_up_date,
            created_at=visit.created_at,
        )


class PrescriptionItemInput(BaseModel):
    generic_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    brand_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    dosage: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    frequency: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    duration: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    route: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)] = "oral"
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class PrescriptionCreateRequest(BaseModel):
    visit_id: str = Field(min_length=1, max_length=36)
    instructions: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    items: list[PrescriptionItemInput] = Field(default_factory=list)


class PrescriptionUpdateRequest(BaseModel):
    instructions: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    items: list[PrescriptionItemInput] = Field(default_factory=list)


class PrescriptionItemResponse(BaseModel):
    id: str
    generic_name: str
    brand_name: str | None
    dosage: str
    frequency: str
    duration: str
    route: str
    notes: str | None

    @classmethod
    def from_model(cls, item) -> "PrescriptionItemResponse":
        return cls(
            id=item.id,
            generic_name=item.generic_name,
            brand_name=item.brand_name,
            dosage=item.dosage,
            frequency=item.frequency,
            duration=item.duration,
            route=item.route,
            notes=item.notes,
        )


class PrescriptionResponse(BaseModel):
    id: str
    clinic_id: str
    visit_id: str
    doctor_id: str
    patient_id: str
    version: int
    status: str
    doctor_name: str | None
    doctor_qualifications: str | None
    doctor_reg_number: str | None
    clinic_address: str | None
    signature_url: str | None
    patient_name: str | None
    patient_age: int | None
    patient_sex: str | None
    instructions: str | None
    finalized_at: datetime | None
    created_at: datetime
    items: list[PrescriptionItemResponse]

    @classmethod
    def from_model(cls, rx) -> "PrescriptionResponse":
        return cls(
            id=rx.id,
            clinic_id=rx.clinic_id,
            visit_id=rx.visit_id,
            doctor_id=rx.doctor_id,
            patient_id=rx.patient_id,
            version=rx.version,
            status=rx.status,
            doctor_name=rx.doctor_name,
            doctor_qualifications=rx.doctor_qualifications,
            doctor_reg_number=rx.doctor_reg_number,
            clinic_address=rx.clinic_address,
            signature_url=rx.signature_url,
            patient_name=rx.patient_name,
            patient_age=rx.patient_age,
            patient_sex=rx.patient_sex,
            instructions=rx.instructions,
            finalized_at=rx.finalized_at,
            created_at=rx.created_at,
            items=[PrescriptionItemResponse.from_model(item) for item in rx.items],
        )


class MedicineTemplateCreateRequest(PrescriptionItemInput):
    pass


class CatalogEntryResponse(BaseModel):
    name: str
    id: str | None = None
    kind: str = "generic"
    strength: str | None = None
    form: str | None = None
    is_fdc: bool = False
    status: str = "active"
    matched_brand: str | None = None

    @classmethod
    def from_entry(cls, entry) -> "CatalogEntryResponse":
        return cls(
            name=entry.name,
            id=entry.id,
            kind=entry.kind,
            strength=entry.strength,
            form=entry.form,
            is_fdc=entry.is_fdc,
            status=entry.status,
            matched_brand=entry.matched_brand,
        )


class MedicineTemplateResponse(BaseModel):
    id: str
    clinic_id: str
    doctor_id: str
    generic_name: str
    brand_name: str | None
    dosage: str
    frequency: str
    duration: str
    route: str
    notes: str | None

    @classmethod
    def from_model(cls, tpl) -> "MedicineTemplateResponse":
        return cls(
            id=tpl.id,
            clinic_id=tpl.clinic_id,
            doctor_id=tpl.doctor_id,
            generic_name=tpl.generic_name,
            brand_name=tpl.brand_name,
            dosage=tpl.dosage,
            frequency=tpl.frequency,
            duration=tpl.duration,
            route=tpl.route,
            notes=tpl.notes,
        )
