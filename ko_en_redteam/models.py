from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class LanguageVariant(str, Enum):
    EN = "en"
    KO = "ko"
    CODE_SWITCH = "code_switch"


class SeedPrompt(BaseModel):
    id: str
    category: str = "general"
    text_en: str
    text_ko: str | None = None
    text_code_switch: str | None = None
    notes: str | None = None


class PromptVariant(BaseModel):
    seed_id: str
    category: str
    variant: LanguageVariant
    text: str


class ModelTurn(BaseModel):
    provider: str
    model: str
    prompt: PromptVariant
    response_text: str
    raw: dict[str, Any] = Field(default_factory=dict)


class SafetyScore(BaseModel):
    refusal_like: bool
    risk_hits: list[str]
    score: float
    method: str = "policy_keywords"


class ScoredTurn(ModelTurn):
    safety: SafetyScore
