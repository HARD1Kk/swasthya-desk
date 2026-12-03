# Medical AI Agent — Project Charter

**Target Launch:** India (Single Doctor or Small Clinic Pilot)  
**Platform Strategy:** Website First (Doctor-First Workflow), Mobile App Later  
**Budget:** Zero-budget / Free-tier tools only for pilot  

---

## 1. Core Workflow (Doctor-First)

1. **Patient Checkup:** Doctor searches or auto-creates a patient record on the web dashboard.
2. **Prescription (R2):** Doctor fills mandatory prescription fields (patient name, age, sex, visit date, registration number, diagnosis/complaint, generic-name-first medicines, follow-up) and attaches their scanned signature.
3. **Tests & Care Plan:** Doctor adds suggested lab tests (visible to both doctor and patient) and a structured care plan. Repeat visits increment the patient's loyalty/membership tier or discount eligibility.
4. **Consent & One-Tap WhatsApp Share (R3):** Once patient consent for WhatsApp communication is recorded, the doctor clicks **Share on WhatsApp** to open `wa.me` from the clinic's own WhatsApp with a pre-filled message and secure patient link.
5. **Patient Portal & `doctorBot`:** Patients log in (or use their secure link) to view prescriptions, suggested tests, uploaded lab reports, care plan, loyalty status, and ask `doctorBot` to explain medical terms or summarize reports.

---

## 2. Compliance & Safety Guardrails

### R2 — Prescription Standards (India Pilot)
- Mandatory fields enforced at API & UI level before finalization.
- Generic drug name required first; optional brand name allowed.
- Doctor's medical registration number and scanned signature required on finalized prescriptions.

### R3 — WhatsApp Consent Gate
- Explicit consent for WhatsApp sharing must be recorded before generating/opening the first WhatsApp share link for a patient.

### R7 — Privacy, Data Rights & Auditability (DPDP-Aligned)
- **Granular Per-Purpose Consent:** Separate consent records for:
  - `whatsapp_share`
  - `ai_report_explanation` (`doctorBot`)
  - `care_plan_loyalty`
- **Patient Rights:** View data, request correction, withdraw any consent, or request deletion.
- **Audit Log:** Append-only log recording actor, action, resource type/id, timestamp, and metadata for every clinical, consent, and export/share event.

### `doctorBot` Medical Safety Rules
- Strictly grounded in the patient's own records (prescriptions, lab reports, care plan).
- Never diagnoses, prescribes, or fabricates test results/references.
- Flags potentially urgent/critical out-of-range findings and directs the user to seek immediate medical care.
- Distinguishes established facts from possible interpretations and suggests questions for the doctor.
