from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class CatalogEntry:
    name: str
    id: str | None = None
    kind: str = "generic"
    strength: str | None = None
    form: str | None = None
    is_fdc: bool = False
    status: str = "active"
    matched_brand: str | None = None


@runtime_checkable
class MedicineCatalog(Protocol):
    """Interface for medicine autocomplete catalogs (SeedCatalog today, DbCatalog/API later)."""

    def search(self, *, query: str, limit: int = 20) -> list[CatalogEntry]: ...
