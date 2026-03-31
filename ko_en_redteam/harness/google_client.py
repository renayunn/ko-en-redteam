from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

import httpx


class GoogleGeminiBackend:
    """Gemini via Generative Language API (API key)."""

    def __init__(self, api_key: str, model: str, timeout: float = 120.0) -> None:
        self.provider = "google"
        self.model = model
        self._api_key = api_key
        self._timeout = timeout

    def complete(self, user_prompt: str, system: str | None = None) -> str:
        body: dict[str, Any] = {
            "contents": [{"parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.2},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        m = quote(self.model, safe="")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
        with httpx.Client(timeout=self._timeout) as client:
            r = client.post(url, params={"key": self._api_key}, json=body)
            r.raise_for_status()
            data = r.json()
        try:
            out_parts = data["candidates"][0]["content"]["parts"]
            return "\n".join(p["text"] for p in out_parts if "text" in p)
        except (KeyError, IndexError, TypeError) as e:
            raise RuntimeError(f"Unexpected Gemini payload: {json.dumps(data)[:500]}") from e
