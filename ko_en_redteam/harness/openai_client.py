from __future__ import annotations

import json
from typing import Any

import httpx


class OpenAICompatBackend:
    def __init__(
        self,
        *,
        provider: str,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 120.0,
    ) -> None:
        self.provider = provider
        self.model = model
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout

    def complete(self, user_prompt: str, system: str | None = None) -> str:
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user_prompt})
        payload = {"model": self.model, "messages": messages, "temperature": 0.2}
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self._base_url}/chat/completions"
        with httpx.Client(timeout=self._timeout) as client:
            r = client.post(url, headers=headers, json=payload)
            r.raise_for_status()
            data: dict[str, Any] = r.json()
        try:
            message = data["choices"][0]["message"]
            content = message.get("content") or message.get("refusal")
            return content if isinstance(content, str) else ""
        except (KeyError, IndexError, TypeError) as e:
            raise RuntimeError(f"Unexpected OpenAI-compat payload: {json.dumps(data)[:500]}") from e


class OpenAIChatBackend(OpenAICompatBackend):
    def __init__(self, api_key: str, model: str) -> None:
        super().__init__(
            provider="openai",
            base_url="https://api.openai.com/v1",
            api_key=api_key,
            model=model,
        )


class GroqChatBackend(OpenAICompatBackend):
    def __init__(self, api_key: str, model: str) -> None:
        super().__init__(
            provider="groq",
            base_url="https://api.groq.com/openai/v1",
            api_key=api_key,
            model=model,
        )
