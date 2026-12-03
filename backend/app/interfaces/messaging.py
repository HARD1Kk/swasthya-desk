from typing import Protocol, runtime_checkable


@runtime_checkable
class MessageSender(Protocol):
    """Interface for patient messaging (free wa.me link today, WhatsApp Cloud API later)."""

    def send_prescription_link(self, *, phone: str, message: str, link: str) -> str: ...
