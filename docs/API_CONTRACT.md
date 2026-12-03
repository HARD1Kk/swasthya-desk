# API Contract (v1 — Doctor-First Pilot)

Base URL: `/api/v1`

## Health
- `GET /health` — Service & DB readiness check.

## Doctor Portal
- `POST /doctors/login` — Authenticate doctor.
- `POST /patients` — Create new patient (or return existing by phone).
- `GET /patients?q=` — Search patients by name, phone, or `patient_code`.
- `POST /visits` — Create a visit + care plan + suggested tests; increments loyalty count.
- `POST /prescriptions` — Create/finalize R2 prescription (validates mandatory fields, generic-name-first items, and doctor signature).
- `POST /prescriptions/{id}/whatsapp-link` — Checks R3 `whatsapp_share` consent; returns `wa.me` deep link with secure patient URL and logs audit event.

## Patient Portal & Privacy (R7)
- `POST /patients/login` — Patient login (phone/OTP or secure token).
- `GET /patients/me/records` — View prescriptions, suggested tests, lab reports, care plan, and loyalty tier.
- `PATCH /patients/me` — Request/apply correction to personal profile fields (audited).
- `DELETE /patients/me` — Soft-delete/anonymize patient data per R7 (audited).
- `GET /patients/me/consents` — List per-purpose consent states.
- `PUT /patients/me/consents/{purpose}` — Grant or withdraw consent (`whatsapp_share`, `ai_report_explanation`, `care_plan_loyalty`).

## Lab Reports & `doctorBot`
- `POST /lab-reports/upload` — Upload PDF/image report, extract text/values, flag out-of-range results.
- `POST /doctor-bot/chat` — Ask `doctorBot` about reports/prescriptions/terms (requires `ai_report_explanation` consent; strictly grounded in patient's own records).
