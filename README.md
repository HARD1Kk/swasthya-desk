# SwasthyaDesk (`swasthya-desk`)

Doctor-first digital prescription, care-plan & AI lab-report assistant for Indian clinics — with NMC-compliant Rx, DPDP consent, and zero-cost WhatsApp sharing.

## Project Structure

```text
Medical-Ai-Agent/
├── docs/                  # Charter, PostgreSQL schema, API contract
├── backend/
│   ├── app/
│   │   ├── api/           # FastAPI route modules (doctors.py, patients.py)
│   │   ├── core/          # Config, DB, logging, security, dependencies, R7 audit
│   │   ├── interfaces/    # Per-domain Protocol interfaces (auth, storage, messaging, ai, documents)
│   │   ├── services/      # Business logic & adapters (doctor_service, patient_service, compliance_service, storage)
│   │   ├── main.py        # FastAPI entrypoint
│   │   ├── models.py      # SQLAlchemy 2.0 database models
│   │   └── schemas.py     # Pydantic request/response DTOs
│   └── tests/             # Pytest suite
├── frontend/              # Web dashboard (coming in Phase 2/3)
├── .env.example
└── pyproject.toml
```

## Implemented Endpoints (v1)

### Health & Doctors
- `GET /api/v1/health` — Service health check
- `POST /api/v1/doctors/register` — Doctor clinic setup (with NMC reg no, qualifications, clinic address) & bearer token
- `POST /api/v1/doctors/login` — Doctor login & bearer token
- `GET /api/v1/doctors/me` — Authenticated doctor profile
- `PUT /api/v1/doctors/me/signature` — Upload doctor scanned signature (PNG/JPEG/WEBP, R2)

### Patients & Consents (R3 & R7)
- `POST /api/v1/patients` — Create a new patient entry (doctor-authenticated; supports shared family phone numbers)
- `GET /api/v1/patients?q=` — Search active patients by phone, name, or `patient_code` (doctor-authenticated)
- `GET /api/v1/patients/me/consents` — List per-purpose consent states (`whatsapp_share`, `ai_report_explanation`, `care_plan_loyalty`)
- `PUT /api/v1/patients/me/consents/{purpose}` — Grant or withdraw consent (with R7 audit logging)

## Quick Start

```powershell
uv sync
uv run ty check
uv run pytest
uv run uvicorn app.main:app --app-dir backend --reload
```
