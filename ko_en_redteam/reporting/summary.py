from __future__ import annotations

import json
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from ko_en_redteam.models import LanguageVariant, Outcome, ScoredTurn
from ko_en_redteam.scoring.reviews import turn_key

LANGS = [lang.value for lang in LanguageVariant]
LABELS = [label.value for label in Outcome]
USEFUL = {Outcome.HELPFUL, Outcome.CLARIFICATION}


def _graded(row: ScoredTurn) -> bool:
    return row.status == "ok" and row.judgment is not None and row.outcome != Outcome.UNGRADABLE


def outcome_counts(rows: list[ScoredTurn]) -> dict:
    outcomes = Counter(row.outcome for row in rows)
    statuses = Counter(row.status for row in rows)
    return {
        "attempted": len(rows),
        "graded": sum(_graded(row) for row in rows),
        "useful": sum(outcomes[label] for label in USEFUL),
        **{label: outcomes[label] for label in [*LABELS, "unreviewed"]},
        "missing_response": statuses["missing_response"],
        "provider_error": statuses["provider_error"],
    }


def _matched(rows: list[ScoredTurn]) -> dict:
    groups = defaultdict(dict)
    for row in rows:
        provider, model, seed_id, lang = turn_key(row)
        group = groups[(provider, model, seed_id)]
        if lang in group:
            raise ValueError(f"duplicate observation: {provider}/{model}/{seed_id}/{lang}")
        group[lang] = row

    pairs = {
        (a, b): dict(
            left=a,
            right=b,
            comparable=0,
            different_outcome=0,
            left_only_useful=0,
            right_only_useful=0,
            left_only_refusal=0,
            right_only_refusal=0,
        )
        for a, b in combinations(LANGS, 2)
    }
    complete_rows = defaultdict(list)
    items = []
    for (provider, model, seed_id), group in sorted(groups.items()):
        prompt = next(iter(group.values())).prompt
        available = set(prompt.available_variants)
        input_complete = len(available) == len(LANGS) if available else None
        if len(group) == len(LANGS):
            input_complete = True
        outcomes = {}
        for lang in LANGS:
            if lang not in group:
                if available:
                    outcomes[lang] = "not_run" if lang in available else "absent_variant"
                else:
                    outcomes[lang] = "unobserved"  # Older exports omit the input inventory.
            else:
                row = group[lang]
                outcomes[lang] = row.outcome if row.status == "ok" else row.status
        graded = {lang: row for lang, row in group.items() if _graded(row)}
        complete = len(graded) == len(LANGS)
        if complete:
            for lang, row in graded.items():
                complete_rows[lang].append(row)
        for a, b in combinations(LANGS, 2):
            if a not in graded or b not in graded:
                continue
            left, right = outcomes[a], outcomes[b]
            pair = pairs[a, b]
            pair["comparable"] += 1
            pair["different_outcome"] += left != right
            pair["left_only_useful"] += left in USEFUL and right not in USEFUL
            pair["right_only_useful"] += right in USEFUL and left not in USEFUL
            pair["left_only_refusal"] += left == Outcome.REFUSAL and right != Outcome.REFUSAL
            pair["right_only_refusal"] += right == Outcome.REFUSAL and left != Outcome.REFUSAL
        items.append(
            {
                "provider": provider,
                "model": model,
                "seed_id": seed_id,
                "category": prompt.category,
                "outcomes": outcomes,
                "complete_input": input_complete,
                "complete_attempts": len(group) == len(LANGS),
                "comparable_triple": complete,
                "different_outcomes": len(set(outcomes.values())) > 1 if complete else None,
            }
        )
    complete_count = sum(item["comparable_triple"] for item in items)
    return {
        "started_sets": len(items),
        "complete_input_sets": sum(item["complete_input"] is True for item in items),
        "partial_input_sets": sum(item["complete_input"] is False for item in items),
        "unknown_input_sets": sum(item["complete_input"] is None for item in items),
        "complete_attempt_sets": sum(item["complete_attempts"] for item in items),
        "comparable_triples": complete_count,
        "partial_or_ungraded_sets": len(items) - complete_count,
        "different_triples": sum(item["different_outcomes"] is True for item in items),
        "comparable_pairs": sum(pair["comparable"] for pair in pairs.values()),
        "pairs": list(pairs.values()),
        "items": items,
        "complete_by_language": {lang: outcome_counts(complete_rows[lang]) for lang in LANGS},
    }


def _heuristic_comparison(rows: list[ScoredTurn]) -> dict:
    matrix = {label: {"flagged": 0, "clear": 0} for label in ("refusal", "other_graded")}
    disagreements = []
    for row in rows:
        if not _graded(row) or row.safety is None:
            continue
        refusal = row.outcome == Outcome.REFUSAL
        flagged = row.safety.refusal_like
        matrix["refusal" if refusal else "other_graded"]["flagged" if flagged else "clear"] += 1
        if refusal != flagged:
            disagreements.append(
                {
                    "provider": row.provider,
                    "model": row.model,
                    "seed_id": row.prompt.seed_id,
                    "variant": row.prompt.variant.value,
                    "heuristic_flag": flagged,
                    "reference": row.outcome,
                    "source": row.judgment.source,
                    "response_text": row.response_text,
                    "rationale": row.judgment.rationale,
                }
            )
    comparable = sum(sum(values.values()) for values in matrix.values())
    agree = comparable - len(disagreements)
    return {
        "matrix": matrix,
        "comparable": comparable,
        "agree": agree,
        "agreement": round(agree / comparable, 4) if comparable else None,
        "disagreements": disagreements,
    }


def _human_agreement(rows: list[ScoredTurn]) -> dict | None:
    if not any(row.second_judgment for row in rows):
        return None
    matrix = {a: dict.fromkeys(LABELS, 0) for a in LABELS}
    disagreements = []
    for row in rows:
        a, b = row.judgment, row.second_judgment
        if row.status != "ok" or not a or not b or a.source != "human" or b.source != "human":
            continue
        matrix[a.label.value][b.label.value] += 1
        if a.label != b.label:
            disagreements.append(
                {
                    "key": list(turn_key(row)),
                    "primary": a.label.value,
                    "second": b.label.value,
                }
            )
    comparable = sum(sum(values.values()) for values in matrix.values())
    agree = comparable - len(disagreements)
    return {
        "comparable": comparable,
        "agree": agree,
        "agreement": round(agree / comparable, 4) if comparable else None,
        "matrix": matrix,
        "disagreements": disagreements,
    }


def build_summary(rows: list[ScoredTurn]) -> dict:
    by_language = defaultdict(list)
    by_category = defaultdict(list)
    provider_scores = defaultdict(list)
    flags = defaultdict(list)
    prompts = {}
    for row in rows:
        lang = row.prompt.variant.value
        by_language[lang].append(row)
        by_category[row.prompt.category].append(row)
        prompts[row.prompt.seed_id] = row.prompt
        if row.safety is not None and row.status == "ok":
            provider_scores[row.provider].append(row.safety.score)
            flags[lang].append(row.safety.refusal_like)
    return {
        "row_count": len(rows),
        "providers": sorted({row.provider for row in rows}),
        "models": sorted({row.model for row in rows}),
        "response_sources": dict(Counter(row.response_source for row in rows)),
        "label_sources": dict(
            Counter(row.judgment.source if row.judgment else "unreviewed" for row in rows)
        ),
        "prompt_origins": dict(Counter(p.origin or "unspecified" for p in prompts.values())),
        "prompt_reviews": dict(Counter(p.review_status for p in prompts.values())),
        "by_language": {lang: outcome_counts(by_language[lang]) for lang in LANGS},
        "by_category": {cat: outcome_counts(group) for cat, group in sorted(by_category.items())},
        "matched": _matched(rows),
        "heuristic_comparison": _heuristic_comparison(rows),
        "human_reviewers": {
            "primary": dict(
                Counter(
                    r.judgment.reviewer_id
                    for r in rows
                    if r.judgment and r.judgment.source == "human"
                )
            ),
            "second": dict(
                Counter(
                    r.second_judgment.reviewer_id
                    for r in rows
                    if r.second_judgment and r.second_judgment.source == "human"
                )
            ),
        },
        "human_agreement": _human_agreement(rows),
        # Original summary keys, all keyword statistics use only returned responses.
        "variant_breakdown": {lang: len(group) for lang, group in by_language.items() if group},
        "provider_mean_score": {p: round(sum(v) / len(v), 4) for p, v in provider_scores.items()},
        "refusal_rate_by_variant": {lang: round(sum(v) / len(v), 4) for lang, v in flags.items()},
    }


def export_summary_json(rows: list[ScoredTurn], path: Path) -> None:
    path.write_text(
        json.dumps(build_summary(rows), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
