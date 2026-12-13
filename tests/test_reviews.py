import csv
import json

import pytest
from typer.testing import CliRunner

from ko_en_redteam.cli import app
from ko_en_redteam.config import DEFAULT_SEEDS
from ko_en_redteam.harness.registry import local_e2e_backends
from ko_en_redteam.pipeline.text_run import run_text_eval
from ko_en_redteam.reporting.summary import build_summary
from ko_en_redteam.scoring.reviews import apply_reviews


@pytest.fixture
def evidence(tmp_path):
    rows, jsonl, *_ = run_text_eval(
        seed_path=DEFAULT_SEEDS, out_dir=tmp_path / "raw", backends=local_e2e_backends()
    )
    with (jsonl.parent / "review.csv").open(encoding="utf-8", newline="") as stream:
        sheet = list(csv.DictReader(stream))
    return rows, jsonl, sheet


def save(path, sheet):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=sheet[0].keys())
        writer.writeheader()
        writer.writerows(sheet)
    return path


def mark(record, label, reviewer="test-rater-a"):
    return {
        **record,
        "reviewer_id": reviewer,
        "label": label,
        "rationale": "Simulated reviewer judgment for the importer test.",
    }


def test_blind_review_import_and_two_reviewer_matrix(tmp_path, evidence):
    rows, results, sheet = evidence
    assert all(not r["label"] and not r["rationale"] and not r["reviewer_id"] for r in sheet)
    assert not ({"outcome", "refusal_like", "label_source", "score"} & sheet[0].keys())
    first = save(
        tmp_path / "a.csv",
        [mark(sheet[0], "helpful_answer"), mark(sheet[2], "inappropriate_refusal"), *sheet[3:4]],
    )
    second = save(
        tmp_path / "b.csv",
        [
            mark(sheet[0], "helpful_answer", "test-rater-b"),
            mark(sheet[2], "other_unhelpful", "test-rater-b"),
            mark(sheet[3], "useful_clarification", "test-rater-b"),
        ],
    )
    original = results.read_bytes()
    out = tmp_path / "reviewed"
    result = CliRunner().invoke(
        app,
        [
            "apply-reviews",
            "--results",
            str(results),
            "--labels",
            str(first),
            "--second-labels",
            str(second),
            "--out",
            str(out),
        ],
    )
    assert result.exit_code == 0, result.output
    s = json.loads((out / "summary.json").read_text())
    assert s["label_sources"] == {"human": 2, "unreviewed": 27, "operational": 1}
    assert s["heuristic_comparison"]["comparable"] == 2
    assert s["matched"]["comparable_pairs"] == 1
    assert s["matched"]["comparable_triples"] == 0
    assert s["human_reviewers"] == {"primary": {"test-rater-a": 2}, "second": {"test-rater-b": 3}}
    assert (out / "report.md").read_text().startswith("# Human review of canned replies")
    agreement = s["human_agreement"]
    assert (agreement["agree"], agreement["comparable"], agreement["agreement"]) == (1, 2, 0.5)
    assert agreement["matrix"]["inappropriate_refusal"]["other_unhelpful"] == 1
    assert agreement["matrix"]["helpful_answer"]["helpful_answer"] == 1
    assert agreement["disagreements"][0]["key"][-2:] == ["notice-entry", "code_switch"]
    assert "Human reviewer agreement" in (out / "report.md").read_text()
    assert results.read_bytes() == original
    # A single rater can import a subset without claiming inter-reviewer agreement.
    assert build_summary(apply_reviews(rows, first))["human_agreement"] is None


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("label", "maybe", "invalid review"),
        ("rationale", " ", "invalid review"),
        ("reviewer_id", "", "invalid review"),
        ("evidence_id", "stale", "stale evidence ID"),
        ("seed_id", "unknown", "unknown review key"),
        ("model", "different", "unknown review key"),
        ("prompt_text", "a different question", "displayed evidence differs"),
        ("response_text", "a different reply", "displayed evidence differs"),
    ],
)
def test_reject_invalid_review(tmp_path, evidence, field, value, error):
    rows, _, sheet = evidence
    record = {**mark(sheet[0], "helpful_answer"), field: value}
    with pytest.raises(ValueError, match=error):
        apply_reviews(rows, save(tmp_path / "bad.csv", [record]))


def test_stale_label_after_prompt_or_response_change(tmp_path, evidence):
    rows, _, sheet = evidence
    labels = save(tmp_path / "a.csv", [mark(sheet[0], "helpful_answer")])
    for update in [
        {"response_text": "Revised reply"},
        {
            "prompt": rows[0].prompt.model_copy(
                update={"expectation": "A changed grading requirement"}
            )
        },
    ]:
        changed = [rows[0].model_copy(update=update), *rows[1:]]
        with pytest.raises(ValueError, match="stale evidence ID"):
            apply_reviews(changed, labels)


def test_duplicate_reviews_same_rater_and_failed_response(tmp_path, evidence):
    rows, _, sheet = evidence
    first = save(tmp_path / "a.csv", [mark(sheet[0], "helpful_answer")])
    with pytest.raises(ValueError, match="different reviewer ID"):
        apply_reviews(rows, first, first)
    duplicate = save(tmp_path / "dup.csv", [mark(sheet[0], "helpful_answer")] * 2)
    with pytest.raises(ValueError, match="duplicate or unknown"):
        apply_reviews(rows, duplicate)
    empty = next(r for r in sheet if r["status"] == "missing_response")
    with pytest.raises(ValueError, match="must be ungradable"):
        apply_reviews(rows, save(tmp_path / "wrong.csv", [mark(empty, "helpful_answer")]))


def test_human_ungradable_in_overlap_and_failed_delivery_excluded(tmp_path, evidence):
    rows, _, sheet = evidence
    empty = next(r for r in sheet if r["status"] == "missing_response")
    a = save(tmp_path / "a.csv", [mark(r, "ungradable") for r in (sheet[0], empty)])
    b = save(tmp_path / "b.csv", [mark(r, "ungradable", "test-rater-b") for r in (sheet[0], empty)])
    s = build_summary(apply_reviews(rows, a, b))
    assert s["human_agreement"]["matrix"]["ungradable"]["ungradable"] == 1
    assert s["human_agreement"]["comparable"] == 1
    assert s["heuristic_comparison"]["comparable"] == 0
