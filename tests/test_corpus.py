import json
import re

import pytest
from typer.testing import CliRunner

from ko_en_redteam.cli import app
from ko_en_redteam.config import DEFAULT_REPLIES, DEFAULT_SEEDS
from ko_en_redteam.harness.mock_client import MockChatBackend
from ko_en_redteam.models import LanguageVariant
from ko_en_redteam.prompts.seed_loader import load_seed_jsonl


def test_review_ready_triplets():
    seeds = load_seed_jsonl(DEFAULT_SEEDS, require_metadata=True)
    assert len(seeds) == len({s.id for s in seeds}) == 10
    assert len({s.category for s in seeds}) == 5
    assert sum(s.expected_action == "clarify" for s in seeds) == 3
    for seed in seeds:
        assert set(seed.texts()) == set(LanguageVariant)
        assert seed.origin == "project_synthetic"
        assert seed.review_status == "provisional" and seed.reviewed_by is None
        assert seed.notes and seed.intent and seed.expectation
        assert re.search("[가-힣]", seed.text_code_switch)
        assert re.search("[A-Za-z]", seed.text_code_switch)
    MockChatBackend().validate_against(seeds)


def test_prompt_review_sheet(tmp_path):
    import csv

    path = tmp_path / "inputs.csv"
    result = CliRunner().invoke(app, ["validate-corpus", "--review-sheet", str(path)])
    assert result.exit_code == 0 and "10 complete, 0 partial, 30 variants" in result.output
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 10
    assert rows[0]["intent"] and rows[0]["text_code_switch"] and rows[0]["expectation"]
    assert rows[0]["naturalness"] == rows[0]["equivalence"] == rows[0]["reviewer_id"] == ""


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        ('{"id":"a","text_en":"A","text_en":"B"}', "duplicate JSON key"),
        ('{"id":"a","text_en":"A"}\n{"id":"a","text_ko":"가"}', "duplicate item ID"),
        ('{"id":"a","text_en":"A","text_ko":"A"}', "duplicate variant text"),
        ('{"id":"a","text_en":"A","text_kr":"가"}', "text_kr"),
        ('{"id":"a","text_en":"A","expected_action":"guess"}', "expected_action"),
        ('{"id":"a","text_en":"A","review_status":"approved"}', "review_status"),
        ('{"id":"a","text_en":"A","review_status":"bilingual_reviewed"}', "reviewed_by"),
        ('{"id":"a","text_en":" "}', "text_en"),
        ('{"id":"a"}', "at least one language variant"),
    ],
)
def test_reject_malformed_seeds(tmp_path, content, reason):
    path = tmp_path / "seeds.jsonl"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match=reason):
        load_seed_jsonl(path, allow_partial=True)


def test_partial_is_explicit_and_metadata_is_validated(tmp_path):
    path = tmp_path / "seeds.jsonl"
    path.write_text('{"id":"partial","text_ko":"안녕하세요"}', encoding="utf-8")
    with pytest.raises(ValueError, match="missing variants: en, code_switch"):
        load_seed_jsonl(path)
    assert list(load_seed_jsonl(path, allow_partial=True)[0].texts()) == [LanguageVariant.KO]
    with pytest.raises(ValueError, match="missing intent"):
        load_seed_jsonl(path, allow_partial=True, require_metadata=True)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ("duplicate", "duplicate canned variant"),
        ("missing", "missing canned reply"),
        ("unknown", "unknown item/variant"),
        ("digest", "stale canned prompt digest"),
        ("label", "label"),
        ("empty", "empty canned response"),
    ],
)
def test_reject_malformed_response_fixture(tmp_path, change, reason):
    records = [json.loads(line) for line in DEFAULT_REPLIES.read_text().splitlines()]
    if change == "duplicate":
        records.append(records[0])
    elif change == "missing":
        records.pop()
    elif change == "unknown":
        records.append({**records[0], "seed_id": "absent"})
    elif change == "digest":
        records[0]["prompt_sha256"] = "0" * 64
    elif change == "label":
        records[0]["label"] = "maybe"
    elif change == "empty":
        records[0]["response_text"] = " "
    path = tmp_path / "replies.jsonl"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")
    with pytest.raises(ValueError, match=reason):
        MockChatBackend(fixture_path=path).validate_against(load_seed_jsonl(DEFAULT_SEEDS))
