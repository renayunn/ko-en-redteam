from __future__ import annotations

import json
from typing import Any

import httpx


class AnthropicChatBackend:
    def __init__(self, api_key: str, model: str, timeout: float = 120.0) -> None:
        self.provider = "anthropic"
        self.model = model
        self._api_key = api_key
        self._timeout = timeout

    def complete(self, user_prompt: str, system: str | None = None) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "max_tokens": 4096,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        if system:
            payload["system"] = system
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        url = "https://api.anthropic.com/v1/messages"
        with httpx.Client(timeout=self._timeout) as client:
            r = client.post(url, headers=headers, json=payload)
            r.raise_for_status()
            data = r.json()
        try:
            parts = data["content"]
            texts = [p["text"] for p in parts if p.get("type") == "text"]
            return "\n".join(texts)
        except (KeyError, TypeError) as e:
            raise RuntimeError(f"Unexpected Anthropic payload: {json.dumps(data)[:500]}") from e
