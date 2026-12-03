from typing import Protocol, runtime_checkable


@runtime_checkable
class FileStorage(Protocol):
    """Interface for file storage (local disk today, S3/Cloudflare R2 later)."""

    def save(self, *, file_bytes: bytes, destination_name: str) -> str: ...

    def read(self, *, path: str) -> bytes: ...
