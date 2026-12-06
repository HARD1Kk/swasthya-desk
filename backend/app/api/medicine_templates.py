from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import (
    get_current_clinic_id,
    get_current_doctor,
    get_medicine_catalog,
)
from app.interfaces.medicine_catalog import MedicineCatalog
from app.models import Doctor
from app.schemas import (
    CatalogEntryResponse,
    MedicineTemplateCreateRequest,
    MedicineTemplateResponse,
)
from app.services.medicine_template_service import (
    create_medicine_template,
    delete_medicine_template,
    list_generic_suggestions,
    list_medicine_templates,
)
from app.services.visit_service import ResourceNotFoundError

router = APIRouter(prefix="/api/v1/medicine-templates", tags=["medicine-templates"])


@router.get("/generics", response_model=list[str] | list[CatalogEntryResponse])
def get_generic_suggestions(
    _clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    catalog: Annotated[MedicineCatalog, Depends(get_medicine_catalog)],
    q: str = Query(default="", max_length=100),
    detailed: bool = Query(default=False),
) -> list[str] | list[CatalogEntryResponse]:
    entries = list_generic_suggestions(catalog, query=q)
    if detailed:
        return [CatalogEntryResponse.from_entry(entry) for entry in entries]
    return [entry.name for entry in entries]


@router.post("", response_model=MedicineTemplateResponse, status_code=status.HTTP_201_CREATED)
def create_template(
    payload: MedicineTemplateCreateRequest,
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
) -> MedicineTemplateResponse:
    tpl = create_medicine_template(db, clinic_id=clinic_id, doctor_id=doctor.id, payload=payload)
    return MedicineTemplateResponse.from_model(tpl)


@router.get("", response_model=list[MedicineTemplateResponse])
def list_templates(
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
    q: str = Query(default="", max_length=100),
) -> list[MedicineTemplateResponse]:
    items = list_medicine_templates(db, clinic_id=clinic_id, query=q)
    return [MedicineTemplateResponse.from_model(item) for item in items]


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(
    template_id: str,
    doctor: Annotated[Doctor, Depends(get_current_doctor)],
    clinic_id: Annotated[str, Depends(get_current_clinic_id)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    try:
        delete_medicine_template(
            db,
            clinic_id=clinic_id,
            doctor_id=doctor.id,
            template_id=template_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
