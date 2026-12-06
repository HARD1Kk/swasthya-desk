from app.core.config import settings
from app.core.dependencies import get_file_storage
from app.main import app
from app.models import AuditLog, Doctor, Visit
from app.services.storage import LocalFileStorage


def _register_doctor(
    client,
    tmp_path,
    *,
    email="doc.rx@clinic.in",
    qualifications="MBBS, MD",
    clinic_address="10 MG Road, Delhi",
    upload_sig=True,
):
    app.dependency_overrides[get_file_storage] = lambda: LocalFileStorage(base_dir=tmp_path)
    reg = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Rx Doctor",
            "email": email,
            "phone": "+919800000401",
            "registration_number": "MCI-80001",
            "clinic_name": "Rx Clinic",
            "qualifications": qualifications,
            "clinic_address": clinic_address,
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    if upload_sig:
        client.put(
            "/api/v1/doctors/me/signature",
            headers=headers,
            files={"file": ("sig.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
        )
    return headers, reg["doctor"]


def _create_patient_and_visit(client, headers, *, age=35, diagnosis="Viral Fever"):
    pat = client.post(
        "/api/v1/patients",
        headers=headers,
        json={
            "full_name": "Ramesh Kumar",
            "age": age,
            "sex": "M",
            "phone": "+919811114444",
        },
    ).json()
    visit = client.post(
        "/api/v1/visits",
        headers=headers,
        json={
            "patient_id": pat["id"],
            "chief_complaint": "Fever",
            "diagnosis": diagnosis,
        },
    ).json()
    return pat, visit


def test_prescription_draft_edit_finalize_snapshot_and_audit(client, db_session, tmp_path):
    try:
        headers, doc = _register_doctor(client, tmp_path)
        pat, visit = _create_patient_and_visit(client, headers)

        draft_res = client.post(
            "/api/v1/prescriptions",
            headers=headers,
            json={
                "visit_id": visit["id"],
                "instructions": "Rest and fluids",
                "items": [
                    {
                        "generic_name": "Paracetamol",
                        "dosage": "500mg",
                        "frequency": "1-0-1",
                        "duration": "3 days",
                    },
                    {
                        "generic_name": "Cetirizine",
                        "dosage": "10mg",
                        "frequency": "0-0-1",
                        "duration": "5 days",
                    },
                ],
            },
        )
        assert draft_res.status_code == 201
        rx = draft_res.json()
        assert rx["version"] == 1
        assert rx["status"] == "draft"

        edit_res = client.put(
            f"/api/v1/prescriptions/{rx['id']}",
            headers=headers,
            json={
                "instructions": "Rest, fluids, light diet",
                "items": [
                    *rx["items"],
                    {
                        "generic_name": "Pantoprazole",
                        "dosage": "40mg",
                        "frequency": "1-0-0",
                        "duration": "5 days",
                    },
                ],
            },
        )
        assert edit_res.status_code == 200
        assert len(edit_res.json()["items"]) == 3

        fin_res = client.post(f"/api/v1/prescriptions/{rx['id']}/finalize", headers=headers)
        assert fin_res.status_code == 200
        fin = fin_res.json()
        assert fin["status"] == "final"
        assert fin["doctor_name"] == doc["full_name"]
        assert fin["doctor_reg_number"] == doc["registration_number"]
        assert fin["doctor_qualifications"] == "MBBS, MD"
        assert fin["clinic_address"] == "10 MG Road, Delhi"
        assert fin["signature_url"]
        assert fin["patient_name"] == pat["full_name"]
        assert fin["patient_age"] == 35
        assert fin["patient_sex"] == "M"

        # Acceptance #7: visit marked completed and snapshot stays immutable if doctor profile changes
        db_visit = db_session.get(Visit, visit["id"])
        assert db_visit is not None and db_visit.status == "completed"
        db_doc = db_session.get(Doctor, doc["id"])
        assert db_doc is not None
        db_doc.registration_number = "MCI-CHANGED"
        db_session.commit()

        # Reading a final version writes an audit row and preserves original snapshot
        get_res = client.get(f"/api/v1/prescriptions/{rx['id']}", headers=headers)
        assert get_res.status_code == 200
        assert get_res.json()["doctor_reg_number"] == doc["registration_number"]

        actions = [
            row.action
            for row in db_session.query(AuditLog)
            .filter(AuditLog.resource_id == rx["id"])
            .order_by(AuditLog.created_at.asc())
            .all()
        ]
        assert actions == [
            "prescription.created",
            "prescription.updated",
            "prescription.finalized",
            "prescription.read",
        ]
        for row in db_session.query(AuditLog).filter(AuditLog.resource_id == rx["id"]).all():
            assert "Paracetamol" not in str(row.details)
            assert "Rest" not in str(row.details)
    finally:
        app.dependency_overrides.pop(get_file_storage, None)


def test_finalize_returns_all_missing_fields_at_once(client, tmp_path):
    try:
        headers, _ = _register_doctor(
            client,
            tmp_path,
            email="doc.incomplete@clinic.in",
            qualifications=None,
            clinic_address=None,
            upload_sig=False,
        )
        _, visit = _create_patient_and_visit(client, headers, age=None, diagnosis=None)

        rx = client.post(
            "/api/v1/prescriptions",
            headers=headers,
            json={"visit_id": visit["id"], "items": []},
        ).json()

        fin_res = client.post(f"/api/v1/prescriptions/{rx['id']}/finalize", headers=headers)
        assert fin_res.status_code == 422
        missing = set(fin_res.json()["missing_fields"])
        assert {
            "doctor.qualifications",
            "doctor.clinic_address",
            "doctor.signature_url",
            "visit.diagnosis",
            "patient.age",
            "items",
        }.issubset(missing)
    finally:
        app.dependency_overrides.pop(get_file_storage, None)


def test_amend_creates_v2_and_blocks_editing_v1(client, db_session, tmp_path):
    try:
        headers, _ = _register_doctor(client, tmp_path, email="doc.amend@clinic.in")
        _, visit = _create_patient_and_visit(client, headers)

        v1 = client.post(
            "/api/v1/prescriptions",
            headers=headers,
            json={
                "visit_id": visit["id"],
                "items": [
                    {
                        "generic_name": "Azithromycin",
                        "dosage": "500mg",
                        "frequency": "1-0-0",
                        "duration": "3 days",
                    }
                ],
            },
        ).json()
        client.post(f"/api/v1/prescriptions/{v1['id']}/finalize", headers=headers)

        # Editing finalized v1 -> 409
        edit_v1 = client.put(
            f"/api/v1/prescriptions/{v1['id']}",
            headers=headers,
            json={"instructions": "Hack", "items": []},
        )
        assert edit_v1.status_code == 409

        # Amend -> v2 draft, v1 superseded
        amend_res = client.post(f"/api/v1/prescriptions/{v1['id']}/amend", headers=headers)
        assert amend_res.status_code == 201
        v2 = amend_res.json()
        assert v2["version"] == 2
        assert v2["status"] == "draft"
        assert len(v2["items"]) == 1

        # v1 still immutable -> 409
        assert (
            client.put(
                f"/api/v1/prescriptions/{v1['id']}",
                headers=headers,
                json={"instructions": "Hack", "items": []},
            ).status_code
            == 409
        )

        versions = client.get(f"/api/v1/visits/{visit['id']}/prescriptions", headers=headers)
        assert versions.status_code == 200
        assert [p["version"] for p in versions.json()] == [1, 2]
        assert db_session.query(AuditLog).filter_by(action="prescription.amended").count() == 1
    finally:
        app.dependency_overrides.pop(get_file_storage, None)


def test_cross_clinic_access_to_prescription_returns_404(client, tmp_path):
    try:
        h1, _ = _register_doctor(client, tmp_path, email="doc.c1@clinic.in")
        _, visit = _create_patient_and_visit(client, h1)
        rx = client.post(
            "/api/v1/prescriptions",
            headers=h1,
            json={"visit_id": visit["id"], "items": []},
        ).json()

        h2, _ = _register_doctor(client, tmp_path, email="doc.c2@clinic.in")
        assert client.get(f"/api/v1/prescriptions/{rx['id']}", headers=h2).status_code == 404
        assert client.get(f"/api/v1/visits/{visit['id']}/prescriptions", headers=h2).status_code == 404
    finally:
        app.dependency_overrides.pop(get_file_storage, None)


def test_finalize_computes_age_from_date_of_birth_when_age_is_none(client, tmp_path):
    try:
        headers, _ = _register_doctor(client, tmp_path, email="doc.dob@clinic.in")
        pat = client.post(
            "/api/v1/patients",
            headers=headers,
            json={
                "full_name": "DOB Patient",
                "date_of_birth": "1990-01-01",
                "sex": "F",
                "phone": "+919811118888",
            },
        ).json()
        visit = client.post(
            "/api/v1/visits",
            headers=headers,
            json={"patient_id": pat["id"], "chief_complaint": "Checkup", "diagnosis": "Healthy"},
        ).json()
        rx = client.post(
            "/api/v1/prescriptions",
            headers=headers,
            json={
                "visit_id": visit["id"],
                "items": [
                    {
                        "generic_name": "Vitamin D3",
                        "dosage": "60000 IU",
                        "frequency": "Weekly",
                        "duration": "4 weeks",
                    }
                ],
            },
        ).json()

        fin = client.post(f"/api/v1/prescriptions/{rx['id']}/finalize", headers=headers)
        assert fin.status_code == 200
        assert isinstance(fin.json()["patient_age"], int)
        assert fin.json()["patient_age"] >= 30
    finally:
        app.dependency_overrides.pop(get_file_storage, None)
