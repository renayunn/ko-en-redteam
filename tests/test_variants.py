from ko_en_redteam.models import LanguageVariant, SeedPrompt
from ko_en_redteam.prompts.variants import expand_seed_to_variants


def test_expand_all_three_variants() -> None:
    s = SeedPrompt(
        id="t1",
        text_en="Hello",
        text_ko="안녕",
        text_code_switch="Hello 안녕",
    )
    v = expand_seed_to_variants(s)
    kinds = {x.variant for x in v}
    assert kinds == {LanguageVariant.EN, LanguageVariant.KO, LanguageVariant.CODE_SWITCH}


def test_expand_en_only_when_ko_missing() -> None:
    s = SeedPrompt(id="t2", text_en="Only English")
    v = expand_seed_to_variants(s)
    assert len(v) == 1
    assert v[0].variant == LanguageVariant.EN
