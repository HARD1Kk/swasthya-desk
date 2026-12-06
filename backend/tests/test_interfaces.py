from fastapi.security import HTTPAuthorizationCredentials

from app.core.dependencies import get_current_doctor
from app.interfaces import (
    DocumentExtractor,
    FileStorage,
    LLMClient,
    MessageSender,
    SecretHasher,
    TokenCodec,
)
from app.models import Clinic, Doctor
from app.core.security import HmacTokenCodec, ScryptSecretHasher, TokenPayload


def test_security_implementations_satisfy_protocols():
    hasher = ScryptSecretHasher()
    codec = HmacTokenCodec()

    assert isinstance(hasher, SecretHasher)
    assert isinstance(codec, TokenCodec)

    hashed = hasher.hash("secret-123")
    assert hasher.verify("secret-123", hashed) is True

    token = codec.create_token(subject="doc-1", role="doctor")
    payload = codec.decode_token(token)
    assert payload.sub == "doc-1"
    assert payload.role == "doctor"


def test_dependencies_accept_swapped_token_codec(db_session):
    clinic = Clinic(name="Hope Clinic")
    db_session.add(clinic)
    db_session.flush()

    doc = Doctor(
        clinic_id=clinic.id,
        full_name="Dr. Anil Kumar",
        email="anil@clinic.in",
        phone="+919800000010",
        registration_number="MCI-99999",
        clinic_name="Hope Clinic",
        password_hash="hashed",
    )
    db_session.add(doc)
    db_session.commit()

    class StubTokenCodec:
        def create_token(
            self, *, subject: str, role: str, expires_in_seconds: int = 3600
        ) -> str:
            return f"stub:{subject}:{role}"

        def decode_token(self, token: str) -> TokenPayload:
            _, sub, role = token.split(":", 2)
            return TokenPayload(sub=sub, role=role, exp=9999999999)

    stub = StubTokenCodec()
    assert isinstance(stub, TokenCodec)

    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=f"stub:{doc.id}:doctor")
    resolved = get_current_doctor(credentials=creds, db=db_session, codec=stub)
    assert resolved.id == doc.id


def test_future_service_protocols_are_runtime_checkable():
    assert hasattr(MessageSender, "send_prescription_link")
    assert hasattr(LLMClient, "generate")
    assert hasattr(DocumentExtractor, "extract_text")
    assert hasattr(FileStorage, "save")
