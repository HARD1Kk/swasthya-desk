from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.interfaces.medicine_catalog import CatalogEntry, MedicineCatalog
from app.models import MedicineTemplate
from app.schemas import MedicineTemplateCreateRequest
from app.services.visit_service import ResourceNotFoundError


def list_generic_suggestions(
    catalog: MedicineCatalog,
    *,
    query: str,
    limit: int = 20,
) -> list[CatalogEntry]:
    return catalog.search(query=query, limit=limit)


def create_medicine_template(
    db: Session,
    *,
    clinic_id: str,
    doctor_id: str,
    payload: MedicineTemplateCreateRequest,
) -> MedicineTemplate:
    tpl = MedicineTemplate(
        clinic_id=clinic_id,
        doctor_id=doctor_id,
        generic_name=payload.generic_name,
        brand_name=payload.brand_name,
        dosage=payload.dosage,
        frequency=payload.frequency,
        duration=payload.duration,
        route=payload.route,
        notes=payload.notes,
    )
    db.add(tpl)
    db.flush()

    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor_id,
        action="medicine_template.created",
        resource_type="medicine_template",
        resource_id=tpl.id,
        details={"clinic_id": clinic_id},
    )
    db.commit()
    db.refresh(tpl)
    return tpl


def list_medicine_templates(db: Session, *, clinic_id: str, query: str) -> list[MedicineTemplate]:
    stmt = select(MedicineTemplate).where(MedicineTemplate.clinic_id == clinic_id)
    term = query.strip()
    if term:
        stmt = stmt.where(MedicineTemplate.generic_name.ilike(f"%{term}%"))
    stmt = stmt.order_by(MedicineTemplate.generic_name.asc()).limit(50)
    return list(db.scalars(stmt).all())


def delete_medicine_template(
    db: Session,
    *,
    clinic_id: str,
    doctor_id: str,
    template_id: str,
) -> None:
    tpl = db.scalar(
        select(MedicineTemplate).where(
            MedicineTemplate.id == template_id,
            MedicineTemplate.clinic_id == clinic_id,
        )
    )
    if tpl is None:
        raise ResourceNotFoundError("Medicine template not found")

    db.delete(tpl)
    record_audit(
        db,
        actor_type="doctor",
        actor_id=doctor_id,
        action="medicine_template.deleted",
        resource_type="medicine_template",
        resource_id=template_id,
        details={"clinic_id": clinic_id},
    )
    db.commit()
