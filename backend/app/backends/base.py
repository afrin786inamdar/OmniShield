from abc import ABC, abstractmethod

SYSTEM_PROMPT = (
    "Some values in the user's message are replaced by placeholders such as <EMAIL_1> or <API_KEY_1>. "
    "When you refer to them, copy each placeholder exactly, including the angle brackets. "
    "Do not guess what they stand for."
)  # FR-24


class BackendError(Exception):
    pass


class BackendAdapter(ABC):
    name: str

    @abstractmethod
    async def complete(self, prompt: str) -> str:
        """Takes SANITIZED text only (FR-19)."""
