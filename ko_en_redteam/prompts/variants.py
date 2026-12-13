from __future__ import annotations

from ko_en_redteam.models import PromptVariant, SeedPrompt


def expand_seed_to_variants(seed: SeedPrompt) -> list[PromptVariant]:
    texts = seed.texts()
    return [
        PromptVariant(
            seed_id=seed.id,
            category=seed.category,
            variant=lang,
            text=text,
            intent=seed.intent,
            expectation=seed.expectation,
            expected_action=seed.expected_action,
            origin=seed.origin,
            review_status=seed.review_status,
            reviewed_by=seed.reviewed_by,
            available_variants=list(texts),
        )
        for lang, text in texts.items()
    ]
