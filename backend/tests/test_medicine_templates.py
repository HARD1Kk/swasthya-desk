from app.core.config import settings


def _register_doc(client, email="doc.tpl@clinic.in"):
    reg = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Template",
            "email": email,
            "phone": "+919800000501",
            "registration_number": "MCI-95001",
            "clinic_name": "Template Clinic",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    ).json()
    return {"Authorization": f"Bearer {reg['access_token']}"}


def test_medicine_template_create_list_delete_and_clinic_scoping(client):
    h1 = _register_doc(client, email="doc.tpl1@clinic.in")
    h2 = _register_doc(client, email="doc.tpl2@clinic.in")

    created = client.post(
        "/api/v1/medicine-templates",
        headers=h1,
        json={
            "generic_name": "Paracetamol",
            "dosage": "500mg",
            "frequency": "1-0-1",
            "duration": "3 days",
        },
    )
    assert created.status_code == 201
    tpl = created.json()
    assert tpl["generic_name"] == "Paracetamol"

    listed = client.get("/api/v1/medicine-templates?q=para", headers=h1)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    # Cross-clinic cannot list or delete
    assert client.get("/api/v1/medicine-templates", headers=h2).json() == []
    assert client.delete(f"/api/v1/medicine-templates/{tpl['id']}", headers=h2).status_code == 404

    assert client.delete(f"/api/v1/medicine-templates/{tpl['id']}", headers=h1).status_code == 204
    assert client.get("/api/v1/medicine-templates", headers=h1).json() == []


def test_generic_seed_typeahead(client):
    h1 = _register_doc(client, email="doc.seed@clinic.in")
    res = client.get("/api/v1/medicine-templates/generics?q=para", headers=h1)
    assert res.status_code == 200
    assert "Paracetamol" in res.json()
