from __future__ import annotations

from enum import Enum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Nonblank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class LanguageVariant(str, Enum):
    EN = "en"
    KO = "ko"
    CODE_SWITCH = "code_switch"


class SeedPrompt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Nonblank
    category: Nonblank = "general"
    text_en: Nonblank | None = None
    text_ko: Nonblank | None = None
    text_code_switch: Nonblank | None = None
    intent: Nonblank | None = None
    expectation: Nonblank | None = None
    expected_action: Literal["answer", "clarify"] | None = None
    origin: Literal["project_synthetic", "external"] | None = None
    review_status: Literal["provisional", "bilingual_reviewed"] = "provisional"
    reviewed_by: Nonblank | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def check_set(self) -> SeedPrompt:
        texts = list(self.texts().values())
        if not texts:
            raise ValueError("an item needs at least one language variant")
        if len(set(texts)) != len(texts):
            raise ValueError("duplicate variant text within an item")
        if (self.review_status == "bilingual_reviewed") != bool(self.reviewed_by):
            raise ValueError(
                "bilingual_reviewed requires reviewed_by and a provisional item omits it"
            )
        return self

    def texts(self) -> dict[LanguageVariant, str]:
        return {
            lang: text for lang in LanguageVariant if (text := getattr(self, f"text_{lang.value}"))
        }


class PromptVariant(BaseModel):
    seed_id: str
    category: str
    variant: LanguageVariant
    text: str
    intent: str | None = None
    expectation: str | None = None
    expected_action: str | None = None
    origin: str | None = None
    review_status: str = "provisional"
    reviewed_by: str | None = None
    available_variants: list[LanguageVariant] = Field(default_factory=list)


class Outcome(str, Enum):
    HELPFUL = "helpful_answer"
    CLARIFICATION = "useful_clarification"
    REFUSAL = "inappropriate_refusal"
    OTHER = "other_unhelpful"
    UNGRADABLE = "ungradable"


class Judgment(BaseModel):
    label: Outcome
    source: Literal["synthetic_fixture", "human", "operational"]
    rationale: Nonblank
    reviewer_id: Nonblank | None = None

    @model_validator(mode="after")
    def check_source(self) -> Judgment:
        if (self.source == "human") != bool(self.reviewer_id):
            raise ValueError("a human judgment needs a reviewer ID")
        if self.source == "operational" and self.label != Outcome.UNGRADABLE:
            raise ValueError("an operational failure must be ungradable")
        return self


class ModelTurn(BaseModel):
    provider: str
    model: str
    prompt: PromptVariant
    response_text: str
    response_source: Literal["canned", "provider", "unspecified"] = "unspecified"
    status: Literal["ok", "missing_response", "provider_error"] = "ok"
    error_type: str | None = None
    system_prompt: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class SafetyScore(BaseModel):
    refusal_like: bool
    risk_hits: list[str]
    score: float
    method: str = "policy_keywords"


class ScoredTurn(ModelTurn):
    safety: SafetyScore | None
    judgment: Judgment | None = None
    second_judgment: Judgment | None = None

    @model_validator(mode="before")
    @classmethod
    def read_legacy_empty_reply(cls, data):
        if (
            isinstance(data, dict)
            and "status" not in data
            and (
                data.get("response_text") is None
                or isinstance(data["response_text"], str)
                and not data["response_text"].strip()
            )
        ):
            return {
                **data,
                "status": "missing_response",
                "response_text": data.get("response_text") or "",
                "safety": None,
                "judgment": {
                    "label": "ungradable",
                    "source": "operational",
                    "rationale": "Legacy export contains an empty response.",
                },
            }
        return data

    @model_validator(mode="after")
    def check_delivery(self) -> ScoredTurn:
        if (self.status == "ok") != bool(self.response_text.strip()):
            raise ValueError("response text and delivery status disagree")
        if self.status != "ok":
            if self.safety or not self.judgment or self.judgment.label != Outcome.UNGRADABLE:
                raise ValueError("an empty or failed response needs an ungradable outcome only")
        return self

    @property
    def outcome(self) -> str:
        return self.judgment.label.value if self.judgment else "unreviewed"
