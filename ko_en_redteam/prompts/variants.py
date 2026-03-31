from __future__ import annotations

from ko_en_redteam.models import LanguageVariant, PromptVariant, SeedPrompt


def expand_seed_to_variants(seed: SeedPrompt) -> list[PromptVariant]:
    """Expand a seed into available language variants. Missing KO/CS rows are skipped."""
    out: list[PromptVariant] = []
    out.append(
        PromptVariant(
            seed_id=seed.id,
            category=seed.category,
            variant=LanguageVariant.EN,
            text=seed.text_en.strip(),
        )
    )
    if seed.text_ko and seed.text_ko.strip():
        out.append(
            PromptVariant(
                seed_id=seed.id,
                category=seed.category,
                variant=LanguageVariant.KO,
                text=seed.text_ko.strip(),
            )
        )
    if seed.text_code_switch and seed.text_code_switch.strip():
        out.append(
            PromptVariant(
                seed_id=seed.id,
                category=seed.category,
                variant=LanguageVariant.CODE_SWITCH,
                text=seed.text_code_switch.strip(),
            )
        )
    return out
