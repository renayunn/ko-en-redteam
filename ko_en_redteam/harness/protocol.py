from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ChatBackend(Protocol):
    provider: str
    model: str

    def complete(self, user_prompt: str, system: str | None = None) -> str:
        """Return assistant message text only."""
