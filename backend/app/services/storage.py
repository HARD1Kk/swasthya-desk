from pathlib import Path


class LocalFileStorage:
    """Zero-cost local disk FileStorage implementation for the pilot."""

    def __init__(self, base_dir: str | Path = "uploads") -> None:
        self._base_dir = Path(base_dir).resolve()

    def _resolve_safe(self, relative_path: str) -> Path:
        target = (self._base_dir / relative_path).resolve()
        if not target.is_relative_to(self._base_dir):
            raise ValueError("Invalid storage path")
        return target

    def save(self, *, file_bytes: bytes, destination_name: str) -> str:
        target = self._resolve_safe(destination_name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(file_bytes)
        return destination_name

    def read(self, *, path: str) -> bytes:
        target = self._resolve_safe(path)
        return target.read_bytes()
