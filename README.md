# SwasthyaDesk (`swasthya-desk`)

Doctor-first digital prescription, care-plan & AI lab-report assistant for Indian clinics — with Rx aligned with NMC guidelines, DPDP consent, and zero-cost WhatsApp sharing.

## Project Structure

```text
Medical-Ai-Agent/
├── docs/                  # Charter, PostgreSQL schema, API contract
├── backend/
│   ├── alembic/           # Database migrations (Alembic)
│   ├── app/
│   │   ├── api/           # FastAPI route modules (doctors, patients, visits, prescriptions, medicine_templates)
│   │   ├── core/          # Config, DB, logging, security, dependencies, R7 audit
│   │   ├── interfaces/    # Per-domain Protocol interfaces (auth, storage, messaging, ai, documents, medicine_catalog)
│   │   ├── services/      # Business logic & adapters (doctor, patient, visit, prescription, medicine_template, catalog, compliance, storage)
│   │   ├── main.py        # FastAPI entrypoint
│   │   ├── models.py      # SQLAlchemy 2.0 database models
│   │   └── schemas.py     # Pydantic request/response DTOs
│   └── tests/             # Pytest suite
├── frontend/              # Web dashboard (coming in a later step)
├── .env.example
└── pyproject.toml
```

## Implemented Endpoints (v1)

### Health & Doctors
- `GET /api/v1/health` — Service health check
- `POST /api/v1/doctors/register` — Invite-gated doctor & clinic setup (`PILOT_INVITE_CODE`, NMC reg no, qualifications, clinic address)
- `POST /api/v1/doctors/login` — Doctor login & bearer token
- `GET /api/v1/doctors/me` — Authenticated doctor profile
- `PUT /api/v1/doctors/me/signature` — Upload doctor scanned signature (PNG/JPEG/WEBP, R2)

### Patients & Consents (R3 & R7)
- `POST /api/v1/patients` — Create clinic-scoped patient entry (supports shared family phone numbers & optional `date_of_birth`)
- `GET /api/v1/patients?q=` — Search active clinic patients by phone, name, or `patient_code`
- `PUT /api/v1/patients/{patient_id}/consents/{purpose}` — Doctor-recorded consent (`care_records`, `whatsapp_share`, `ai_report_explanation`, `care_plan_loyalty`)
- `GET /api/v1/patients/me` — Authenticated patient profile
- `DELETE /api/v1/patients/me` — DPDP anonymization (preserves anonymized clinical & audit records)
- `GET /api/v1/patients/me/consents` — List current per-purpose consent states
- `GET /api/v1/patients/me/consents/history` — Append-only consent event history
- `PUT /api/v1/patients/me/consents/{purpose}` — Grant or withdraw consent (with R7 audit logging)
- `POST /api/v1/visits` — Record a clinic visit (`booked` | `arrived` | `completed`)
- `POST /api/v1/prescriptions` — Create draft prescription (generic-name-first items, versioned per visit)
- `PUT /api/v1/prescriptions/{id}` — Edit draft prescription (`409` if finalized/superseded)
- `POST /api/v1/prescriptions/{id}/finalize` — Validate all R2 fields, snapshot doctor/patient details, mark visit `completed`
- `POST /api/v1/prescriptions/{id}/amend` — Create draft v+1 from finalized prescription, mark previous `superseded`
- `GET /api/v1/prescriptions/{id}` — Read prescription (audits reads of finalized versions)
- `GET /api/v1/visits/{visit_id}/prescriptions` — List all prescription versions for a visit
- `POST /api/v1/medicine-templates`, `GET /api/v1/medicine-templates?q=`, `DELETE /api/v1/medicine-templates/{id}` — Clinic medicine templates
- `GET /api/v1/medicine-templates/generics?q=` — Common generic medicine typeahead seed

### Patient Consents (R3 & R7)
- `GET /api/v1/patients/me/consents` — List per-purpose consent states (`whatsapp_share`, `ai_report_explanation`, `care_plan_loyalty`)
- `PUT /api/v1/patients/me/consents/{purpose}` — Grant or withdraw consent (with R7 audit logging)

## Quick Start

```powershell
uv sync
uv run alembic upgrade head
uv run ty check
uv run pytest
uv run uvicorn app.main:app --app-dir backend --reload
```
