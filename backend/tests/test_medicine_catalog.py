from app.core.config import settings
from app.main import app


def test_seed_catalog_satisfies_protocol_and_filters():
    from app.interfaces.medicine_catalog import CatalogEntry, MedicineCatalog
    from app.services.catalog_service import SeedCatalog

    catalog = SeedCatalog()
    assert isinstance(catalog, MedicineCatalog)

    results = catalog.search(query="para", limit=10)
    assert len(results) == 1
    assert isinstance(results[0], CatalogEntry)
    assert results[0].name == "Paracetamol"
    assert results[0].kind == "generic"
    assert results[0].status == "active"


def test_generics_endpoint_accepts_swapped_catalog_and_detailed_mode(client):
    from app.core.dependencies import get_medicine_catalog
    from app.interfaces.medicine_catalog import CatalogEntry

    class StubCatalog:
        def search(self, *, query: str, limit: int = 20) -> list[CatalogEntry]:
            return [
                CatalogEntry(
                    name="Paracetamol 650 mg",
                    id="gen-1",
                    kind="generic",
                    strength="650 mg",
                    form="Tablet",
                    is_fdc=False,
                    status="active",
                    matched_brand="Dolo 650",
                )
            ]

    reg = client.post(
        "/api/v1/doctors/register",
        json={
            "full_name": "Dr. Cat",
            "email": "doc.cat@clinic.in",
            "phone": "+919800000901",
            "registration_number": "MCI-99001",
            "clinic_name": "Cat Clinic",
            "password": "password-123",
            "invite_code": settings.pilot_invite_code,
        },
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    app.dependency_overrides[get_medicine_catalog] = lambda: StubCatalog()
    try:
        # Backward-compatible list[str]
        res = client.get("/api/v1/medicine-templates/generics?q=dolo", headers=headers)
        assert res.status_code == 200
        assert res.json() == ["Paracetamol 650 mg"]

        # Detailed mode returns optional catalog metadata
        det = client.get(
            "/api/v1/medicine-templates/generics?q=dolo&detailed=true",
            headers=headers,
        )
        assert det.status_code == 200
        items = det.json()
        assert len(items) == 1
        assert items[0]["name"] == "Paracetamol 650 mg"
        assert items[0]["matched_brand"] == "Dolo 650"
        assert items[0]["strength"] == "650 mg"
    finally:
        app.dependency_overrides.pop(get_medicine_catalog, None)
