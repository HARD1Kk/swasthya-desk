from typing import Protocol, runtime_checkable


@runtime_checkable
class DocumentExtractor(Protocol):
    """Interface for lab report extraction (PyMuPDF/Tesseract today, cloud OCR later)."""

    def extract_text(self, *, file_bytes: bytes, filename: str) -> str: ...
