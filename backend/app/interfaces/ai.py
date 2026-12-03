from typing import Protocol, runtime_checkable


@runtime_checkable
class LLMClient(Protocol):
    """Interface for AI inference (free-tier Gemini/Groq today, paid models later)."""

    def generate(self, *, system_prompt: str, user_prompt: str) -> str: ...
