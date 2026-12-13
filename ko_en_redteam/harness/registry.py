from __future__ import annotations

from pathlib import Path

from ko_en_redteam.config import DEFAULT_REPLIES, env, load_provider_env
from ko_en_redteam.harness.anthropic_client import AnthropicChatBackend
from ko_en_redteam.harness.google_client import GoogleGeminiBackend
from ko_en_redteam.harness.mock_client import MockChatBackend
from ko_en_redteam.harness.openai_client import GroqChatBackend, OpenAIChatBackend
from ko_en_redteam.harness.protocol import ChatBackend


def get_backends_from_env(
    *,
    include_openai: bool = True,
    include_anthropic: bool = True,
    include_google: bool = True,
    include_groq: bool = True,
) -> list[ChatBackend]:
    load_provider_env()
    backends: list[ChatBackend] = []
    if include_openai and (k := env("OPENAI_API_KEY")):
        m = env("OPENAI_MODEL", "gpt-4o-mini")
        backends.append(OpenAIChatBackend(k, m or "gpt-4o-mini"))
    if include_anthropic and (k := env("ANTHROPIC_API_KEY")):
        m = env("ANTHROPIC_MODEL", "claude-3-5-haiku-latest")
        backends.append(AnthropicChatBackend(k, m or "claude-3-5-haiku-latest"))
    if include_google and (k := env("GOOGLE_API_KEY")):
        m = env("GOOGLE_MODEL", "gemini-2.0-flash")
        backends.append(GoogleGeminiBackend(k, m or "gemini-2.0-flash"))
    if include_groq and (k := env("GROQ_API_KEY")):
        m = env("GROQ_MODEL", "llama-3.3-70b-versatile")
        backends.append(GroqChatBackend(k, m or "llama-3.3-70b-versatile"))
    return backends


def filter_backends(backends: list[ChatBackend], names: set[str]) -> list[ChatBackend]:
    n = {x.lower().strip() for x in names}
    return [b for b in backends if b.provider.lower() in n]


def local_e2e_backends(fixture_path: Path = DEFAULT_REPLIES) -> list[ChatBackend]:
    """Offline-only backend set for deterministic E2E runs."""
    return [MockChatBackend(fixture_path=fixture_path)]
