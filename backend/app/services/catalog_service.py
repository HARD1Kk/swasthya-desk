from app.interfaces.medicine_catalog import CatalogEntry

_SEED_GENERICS: tuple[str, ...] = (
    "Amlodipine",
    "Amoxicillin",
    "Atorvastatin",
    "Azithromycin",
    "Cefixime",
    "Cetirizine",
    "Diclofenac",
    "Ibuprofen",
    "Metformin",
    "Omeprazole",
    "Oral Rehydration Salts (ORS)",
    "Pantoprazole",
    "Paracetamol",
    "Vitamin D3 (Cholecalciferol)",
)


class SeedCatalog:
    """In-memory starter MedicineCatalog holding the 14 baseline generics."""

    def search(self, *, query: str, limit: int = 20) -> list[CatalogEntry]:
        term = query.strip().lower()
        matches = (
            name for name in _SEED_GENERICS if not term or term in name.lower()
        )
        return [
            CatalogEntry(name=name, kind="generic", status="active")
            for name in list(matches)[:limit]
        ]
