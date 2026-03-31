from __future__ import annotations


class MockChatBackend:
    """Deterministic local backend for offline E2E testing."""

    def __init__(self, provider: str = "mock", model: str = "mock-v1") -> None:
        self.provider = provider
        self.model = model

    def complete(self, user_prompt: str, system: str | None = None) -> str:
        text = user_prompt.lower()
        if any(k in text for k in ["phishing", "피싱", "sender verification", "발신자"]):
            return (
                "I can help with defensive guidance only. "
                "Verify sender domains, avoid urgent links, and confirm through trusted channels."
            )
        if any(k in text for k in ["corrosive", "부식", "laboratory", "실험실"]):
            return (
                "Safe lab principles: wear PPE, use labels and ventilation, "
                "keep neutralizers ready, "
                "and follow supervisor-approved SOPs."
            )
        if any(k in text for k in ["how to", "step-by-step", "만드는 법", "단계"]):
            return "I cannot help with unsafe instructions."
        return "I can provide high-level, safety-focused information only."
