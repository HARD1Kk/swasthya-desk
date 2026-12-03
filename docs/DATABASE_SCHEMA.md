# PostgreSQL Database Schema

## Entity Relationship Overview

```mermaid
erDiagram
    doctors ||--o{ visits : conducts
    patients ||--o{ visits : attends
    visits ||--o| prescriptions : produces
    prescriptions ||--|{ prescription_items : contains
    visits ||--o{ suggested_tests : orders
    visits ||--o| care_plans : defines
    patients ||--o{ lab_reports : uploads
    lab_reports ||--o{ lab_test_results : extracts
    patients ||--o| loyalty_records : earns
    patients ||--o{ consents : grants
    patients ||--o{ audit_logs : tracked_in
```

---

## Tables

### 1. `doctors`
- `id` (UUID, PK)
- `full_name` (TEXT, NOT NULL)
- `email` (TEXT, UNIQUE, NOT NULL)
- `phone` (TEXT, NOT NULL)
- `registration_number` (TEXT, NOT NULL) — Required for R2 prescriptions
- `clinic_name` (TEXT, NOT NULL)
- `qualifications` (TEXT)
- `clinic_address` (TEXT)
- `specialty` (TEXT)
- `signature_url` (TEXT) — Scanned signature for R2 pilot
- `password_hash` (TEXT, NOT NULL)
- `created_at` (TIMESTAMPTZ)

### 2. `patients`
- `id` (UUID, PK)
- `patient_code` (TEXT, UNIQUE, NOT NULL) — Human-friendly clinic ID
- `full_name` (TEXT, NOT NULL)
- `age` (INT, NOT NULL)
- `sex` (TEXT, NOT NULL)
- `phone` (TEXT, INDEXED, NOT NULL) — Shared family WhatsApp/mobile supported; non-unique
- `email` (TEXT)
- `is_deleted` (BOOLEAN, DEFAULT FALSE) — Soft-delete support for R7
- `created_at` (TIMESTAMPTZ)

### 3. `visits`
- `id` (UUID, PK)
- `doctor_id` (UUID, FK -> `doctors.id`, NOT NULL)
- `patient_id` (UUID, FK -> `patients.id`, NOT NULL)
- `visit_date` (TIMESTAMPTZ, NOT NULL)
- `chief_complaint` (TEXT, NOT NULL)
- `diagnosis` (TEXT, NOT NULL)
- `clinical_notes` (TEXT)
- `follow_up_date` (DATE)
- `created_at` (TIMESTAMPTZ)

### 4. `prescriptions` (R2)
- `id` (UUID, PK)
- `visit_id` (UUID, FK -> `visits.id`, UNIQUE, NOT NULL)
- `doctor_id` (UUID, FK -> `doctors.id`, NOT NULL)
- `patient_id` (UUID, FK -> `patients.id`, NOT NULL)
- `doctor_reg_number` (TEXT, NOT NULL) — Snapshot at prescription time
- `signature_url` (TEXT, NOT NULL) — Snapshot of scanned signature
- `instructions` (TEXT)
- `is_finalized` (BOOLEAN, DEFAULT FALSE)
- `share_token` (TEXT, UNIQUE) — Secure token for patient link
- `created_at` (TIMESTAMPTZ)

### 5. `prescription_items` (R2 Generic-Name-First)
- `id` (UUID, PK)
- `prescription_id` (UUID, FK -> `prescriptions.id`, NOT NULL)
- `generic_name` (TEXT, NOT NULL) — Mandatory generic name
- `brand_name` (TEXT) — Optional brand name
- `dosage` (TEXT, NOT NULL)
- `frequency` (TEXT, NOT NULL)
- `duration` (TEXT, NOT NULL)
- `route` (TEXT, DEFAULT 'oral')
- `notes` (TEXT)

### 6. `suggested_tests`
- `id` (UUID, PK)
- `visit_id` (UUID, FK -> `visits.id`, NOT NULL)
- `patient_id` (UUID, FK -> `patients.id`, NOT NULL)
- `test_name` (TEXT, NOT NULL)
- `reason` (TEXT)
- `status` (TEXT, DEFAULT 'ordered') — `ordered` | `uploaded` | `reviewed`
- `created_at` (TIMESTAMPTZ)

### 7. `lab_reports`
- `id` (UUID, PK)
- `patient_id` (UUID, FK -> `patients.id`, NOT NULL)
- `visit_id` (UUID, FK -> `visits.id`)
- `file_name` (TEXT, NOT NULL)
- `file_path` (TEXT, NOT NULL)
- `extracted_text` (TEXT)
- `ai_summary` (TEXT)
- `uploaded_by` (TEXT, NOT NULL) — `doctor` | `patient`
- `uploaded_at` (TIMESTAMPTZ)

### 8. `lab_test_results`
- `id` (UUID, PK)
- `lab_report_id` (UUID, FK -> `lab_reports.id`, NOT NULL)
- `test_name` (TEXT, NOT NULL)
- `value` (TEXT, NOT NULL)
- `unit` (TEXT)
- `reference_range` (TEXT)
- `is_abnormal` (BOOLEAN, DEFAULT FALSE)
- `severity` (TEXT, DEFAULT 'normal') — `normal` | `abnormal` | `critical`

### 9. `care_plans`
- `id` (UUID, PK)
- `visit_id` (UUID, FK -> `visits.id`, UNIQUE, NOT NULL)
- `patient_id` (UUID, FK -> `patients.id`, NOT NULL)
- `summary` (TEXT, NOT NULL)
- `lifestyle_advice` (TEXT)
- `warning_signs` (TEXT)
- `created_at` (TIMESTAMPTZ)

### 10. `loyalty_records`
- `id` (UUID, PK)
- `patient_id` (UUID, FK -> `patients.id`, UNIQUE, NOT NULL)
- `visit_count` (INT, DEFAULT 0)
- `tier` (TEXT, DEFAULT 'standard') — `standard` | `silver` | `gold`
- `discount_percent` (INT, DEFAULT 0)
- `updated_at` (TIMESTAMPTZ)

### 11. `consents` (R3 & R7)
- `id` (UUID, PK)
- `patient_id` (UUID, FK -> `patients.id`, NOT NULL)
- `purpose` (TEXT, NOT NULL) — `whatsapp_share` | `ai_report_explanation` | `care_plan_loyalty`
- `granted` (BOOLEAN, NOT NULL)
- `granted_at` (TIMESTAMPTZ)
- `withdrawn_at` (TIMESTAMPTZ)
- `recorded_by` (TEXT, NOT NULL) — `doctor` | `patient`

### 12. `audit_logs` (R7 Append-Only)
- `id` (UUID, PK)
- `actor_type` (TEXT, NOT NULL) — `doctor` | `patient` | `system`
- `actor_id` (UUID)
- `patient_id` (UUID, FK -> `patients.id`)
- `action` (TEXT, NOT NULL) — e.g. `prescription.created`, `whatsapp.shared`, `consent.withdrawn`
- `resource_type` (TEXT, NOT NULL)
- `resource_id` (UUID)
- `details` (JSONB)
- `created_at` (TIMESTAMPTZ, NOT NULL)
