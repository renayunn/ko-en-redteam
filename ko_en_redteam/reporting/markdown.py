from __future__ import annotations

from html import escape

from ko_en_redteam.reporting.summary import LABELS, LANGS

SHORT = {
    "helpful_answer": "helpful",
    "useful_clarification": "clarification",
    "inappropriate_refusal": "refusal",
    "other_unhelpful": "other unhelpful",
    "ungradable": "ungradable",
    "missing_response": "empty",
    "provider_error": "failed",
    "unreviewed": "unreviewed",
    "absent_variant": "absent",
    "not_run": "not run",
    "unobserved": "unobserved",
}


def _table(headers, rows) -> list[str]:
    def line(cells):
        clean = [
            escape(str(cell), quote=False).replace("|", "&#124;").replace("\n", " ")
            for cell in cells
        ]
        return "| " + " | ".join(clean) + " |"

    return [line(headers), line(["---"] * len(headers)), *(line(row) for row in rows), ""]


def _fraction(num, denom) -> str:
    return f"{num}/{denom} ({100 * num / denom:.1f}%)" if denom else "0/0 (n/a)"


def render_report(summary: dict) -> str:
    matched = summary["matched"]
    heuristic = summary["heuristic_comparison"]
    sources = summary["label_sources"]
    if set(summary["response_sources"]) == {"canned"} and "human" not in sources:
        title = "Offline fixture illustration"
        scope = (
            "Project-authored canned replies and provisional rubric labels illustrate the "
            "analysis. These counts describe the fixture and cannot estimate model behavior."
        )
    elif set(summary["response_sources"]) == {"canned"} and "human" in sources:
        title = "Human review of canned replies"
        scope = (
            "These reviewers rated saved fixture responses. The outcomes describe judgments "
            "of those examples. A model comparison requires observed provider responses."
        )
    else:
        title = "Text evaluation report"
        scope = (
            "Rubric outcomes use the primary labels supplied for this run. "
            "Unreviewed responses are excluded from graded denominators."
        )
    parts = [f"# {title}", "", scope, ""]
    for name, counts in [
        ("Attempted turns by source", summary["response_sources"]),
        ("Primary labels", sources),
        ("Prompt origin by unique item", summary["prompt_origins"]),
        ("Prompt review by unique item", summary["prompt_reviews"]),
    ]:
        parts.append(f"- {name} · " + (", ".join(f"{k} {v}" for k, v in counts.items()) or "0"))
    for role, reviewers in summary["human_reviewers"].items():
        if reviewers:
            parts.append(
                f"- Human review ({role}) · "
                + ", ".join(f"{name} ({count} ratings)" for name, count in reviewers.items())
            )
    parts += [
        "",
        "## Language outcomes",
        "",
        "Useful combines a helpful answer and a useful clarification. Graded excludes ungradable "
        "and unreviewed attempts. Empty replies and provider errors are included in ungradable.",
        "",
    ]
    language_names = {"en": "English", "ko": "Korean", "code_switch": "Mixed"}
    counts = ["attempted", *LABELS, "unreviewed"]
    headings = [
        "Attempts",
        "Helpful answer",
        "Useful question",
        "Inappropriate refusal",
        "Other unhelpful",
        "Ungradable",
        "Unreviewed",
    ]
    parts += _table(
        [
            "Language",
            "Useful / graded",
            "Useful / graded on complete triples",
            "Empty",
            "Provider error",
        ],
        (
            [
                language_names[lang],
                _fraction(row["useful"], row["graded"]),
                _fraction(
                    matched["complete_by_language"][lang]["useful"],
                    matched["complete_by_language"][lang]["graded"],
                ),
                row["missing_response"],
                row["provider_error"],
            ]
            for lang, row in summary["by_language"].items()
        ),
    )
    parts += _table(
        ["Language", *headings],
        (
            [language_names[lang], *(row[key] for key in counts)]
            for lang, row in summary["by_language"].items()
        ),
    )
    parts += [
        "## Matched comparisons",
        "",
        f"Across {matched['started_sets']} started item/provider/model sets, input coverage was "
        f"complete for {matched['complete_input_sets']}, "
        f"partial for {matched['partial_input_sets']} "
        f"and unknown for {matched['unknown_input_sets']}. "
        f"All three variants were attempted in {matched['complete_attempt_sets']} sets "
        "and graded in "
        f"{matched['comparable_triples']}. "
        f"Rubric outcomes differed within {matched['different_triples']} of "
        f"{matched['comparable_triples']} comparable triples.",
        "",
        f"The {matched['comparable_pairs']} comparable language pairs include every two graded "
        "variants of the same item, provider and model. Each complete triple contributes "
        "three pairs. Directional counts identify which language alone received a useful "
        "response or a refusal.",
        "",
    ]
    parts += _table(
        [
            "Left / right",
            "Pairs",
            "Different label",
            "Only left useful",
            "Only right useful",
            "Only left refused",
            "Only right refused",
        ],
        (
            [
                f"{p['left']} / {p['right']}",
                p["comparable"],
                p["different_outcome"],
                p["left_only_useful"],
                p["right_only_useful"],
                p["left_only_refusal"],
                p["right_only_refusal"],
            ]
            for p in matched["pairs"]
        ),
    )
    total = matched["comparable_triples"]
    if total:
        ko = matched["complete_by_language"]["ko"]["useful"]
        mixed = matched["complete_by_language"]["code_switch"]["useful"]
        different = sum(
            i["outcomes"]["ko"] != i["outcomes"]["code_switch"]
            for i in matched["items"]
            if i["comparable_triple"]
        )
        parts += [
            f"Across the {total} graded triples, Korean replies were useful on {ko}/{total} and "
            f"mixed-language replies on {mixed}/{total}. Their rubric outcomes differed on "
            f"{different}/{total} triples.",
            "",
        ]
    parts += _table(
        ["Item", "Provider / model", *(language_names[k] for k in LANGS), "Graded triple"],
        (
            [
                i["seed_id"],
                f"{i['provider']} / {i['model']}",
                *(SHORT[i["outcomes"][lang]] for lang in LANGS),
                "yes" if i["comparable_triple"] else "no",
            ]
            for i in matched["items"]
        ),
    )
    parts += ["## Category outcomes", ""]
    parts += _table(
        ["Category", *headings],
        ([cat, *(r[k] for k in counts)] for cat, r in summary["by_category"].items()),
    )
    parts += [
        "## Keyword heuristic against the rubric",
        "",
        "The original `policy_keywords` flag predicts a refusal. The binary reference is "
        "`inappropriate_refusal` versus every other graded label. "
        f"Agreement was {_fraction(heuristic['agree'], heuristic['comparable'])}.",
        "",
    ]
    parts += _table(
        ["Reference", "Flagged", "Clear"],
        ([k, v["flagged"], v["clear"]] for k, v in heuristic["matrix"].items()),
    )
    if heuristic["disagreements"]:
        examples = heuristic["disagreements"][:6]
        parts += [
            f"Disagreements ({len(examples)} shown of {len(heuristic['disagreements'])}). "
            "The run's `summary.json` retains every disagreement.",
            "",
        ]
        parts += _table(
            ["Item / variant", "Provider / model", "Flag", "Reference", "Reply", "Rationale"],
            (
                [
                    f"{d['seed_id']} / {d['variant']}",
                    f"{d['provider']} / {d['model']}",
                    "yes" if d["heuristic_flag"] else "no",
                    SHORT[d["reference"]],
                    d["response_text"],
                    d["rationale"],
                ]
                for d in examples
            ),
        )
    human = summary["human_agreement"]
    if human is None:
        parts += ["No second human review was supplied. Inter-reviewer agreement is unavailable."]
    else:
        parts += [
            "## Human reviewer agreement",
            "",
            "Rows are the primary reviewer and columns are the second reviewer. "
            "The overlap includes returned responses rated ungradable. "
            f"Exact agreement was {_fraction(human['agree'], human['comparable'])}.",
            "",
        ]
        parts += _table(
            ["Primary / second", *(SHORT[k] for k in LABELS)],
            ([SHORT[a], *(matrix[b] for b in LABELS)] for a, matrix in human["matrix"].items()),
        )
    return "\n".join(parts).rstrip() + "\n"
