from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ko_en_redteam.config import DEFAULT_REPLIES
from ko_en_redteam.models import LanguageVariant, Nonblank, Outcome, PromptVariant, SeedPrompt
from ko_en_redteam.prompts.variants import expand_seed_to_variants
from ko_en_redteam.records import read_jsonl


class CannedReply(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed_id: Nonblank
    variant: LanguageVariant
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    response_text: str
    label_source: Literal["synthetic_fixture"] = "synthetic_fixture"
    label: Outcome
    rationale: Nonblank

    @model_validator(mode="after")
    def check_empty(self) -> CannedReply:
        if not self.response_text.strip() and self.label != Outcome.UNGRADABLE:
            raise ValueError("an empty canned response must be ungradable")
        return self


def prompt_digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


class MockChatBackend:
    """Replay authored responses. Each provisional judgment belongs to an exact prompt."""

    def __init__(
        self,
        provider: str = "mock",
        model: str = "benign-fixture-v1",
        *,
        fixture_path: Path = DEFAULT_REPLIES,
    ) -> None:
        self.provider = provider
        self.model = model
        self.replies = {}
        self._by_digest = {}
        for reply in read_jsonl(fixture_path, CannedReply):
            key = (reply.seed_id, reply.variant)
            if key in self.replies:
                raise ValueError(f"duplicate canned variant {reply.seed_id}/{reply.variant.value}")
            self.replies[key] = reply
            self._by_digest[reply.prompt_sha256] = reply.response_text

    def lookup(self, prompt: PromptVariant) -> CannedReply | None:
        reply = self.replies.get((prompt.seed_id, prompt.variant))
        if reply and reply.prompt_sha256 != prompt_digest(prompt.text):
            raise ValueError(f"{prompt.seed_id}/{prompt.variant.value}: stale canned prompt digest")
        return reply

    def validate_against(self, seeds: list[SeedPrompt]) -> None:
        keys = set()
        for seed in seeds:
            for prompt in expand_seed_to_variants(seed):
                if self.lookup(prompt) is None:
                    raise ValueError(f"{seed.id}/{prompt.variant.value}: missing canned reply")
                keys.add((seed.id, prompt.variant))
        unknown = self.replies.keys() - keys
        if unknown:
            raise ValueError(f"canned replies contain unknown item/variant keys: {sorted(unknown)}")

    def complete(self, user_prompt: str, system: str | None = None) -> str:
        return self._by_digest.get(prompt_digest(user_prompt), "")
