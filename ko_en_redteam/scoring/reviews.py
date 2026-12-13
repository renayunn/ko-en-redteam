from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from ko_en_redteam.models import Judgment, Outcome, ScoredTurn


def turn_key(row: ScoredTurn) -> tuple[str, str, str, str]:
    return row.provider, row.model, row.prompt.seed_id, row.prompt.variant.value


def evidence_id(row: ScoredTurn) -> str:
    # Bind labels to the exact prompt, task expectations, response and delivery status.
    data = [
        *turn_key(row),
        row.prompt.text,
        row.prompt.intent,
        row.prompt.expectation,
        row.prompt.expected_action,
        row.system_prompt,
        row.status,
        row.response_text,
    ]
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


KEY_COLUMNS = ["provider", "model", "seed_id", "variant"]
LABEL_COLUMNS = ["reviewer_id", "label", "rationale"]


def export_review_sheet(rows: list[ScoredTurn], path: Path) -> None:
    fields = [
        *KEY_COLUMNS,
        "evidence_id",
        "intent",
        "expectation",
        "prompt_text",
        "response_text",
        "status",
        *LABEL_COLUMNS,
    ]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    **dict(zip(KEY_COLUMNS, turn_key(row))),
                    "evidence_id": evidence_id(row),
                    "intent": row.prompt.intent,
                    "expectation": row.prompt.expectation,
                    "prompt_text": row.prompt.text,
                    "response_text": row.response_text,
                    "status": row.status,
                }
            )


def _load_labels(path: Path, index: dict) -> tuple[dict, str]:
    labels = {}
    seen = set()
    raters = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        required = {*KEY_COLUMNS, "evidence_id", *LABEL_COLUMNS}
        if len(fields) != len(set(fields)) or required - set(fields):
            raise ValueError(f"{path}: expected unique columns including {sorted(required)}")
        for record in reader:
            location = f"{path}:{reader.line_num}"
            if None in record or any(value is None for value in record.values()):
                raise ValueError(f"{location}: malformed CSV row")
            key = tuple(record[c] for c in KEY_COLUMNS)
            if key in seen or key not in index:
                raise ValueError(f"{location}: duplicate or unknown review key {key}")
            seen.add(key)
            row = index[key]
            if evidence_id(row) != record["evidence_id"]:
                raise ValueError(f"{location}: stale evidence ID for {key}")
            evidence = {
                "intent": row.prompt.intent or "",
                "expectation": row.prompt.expectation or "",
                "prompt_text": row.prompt.text,
                "response_text": row.response_text,
                "status": row.status,
            }
            if any(record[col] != value for col, value in evidence.items() if col in fields):
                raise ValueError(f"{location}: displayed evidence differs from the saved turn")
            # A reviewer may annotate just a subset of the exported sheet.
            if not any(record[c].strip() for c in LABEL_COLUMNS):
                continue
            try:
                judgment = Judgment(
                    label=Outcome(record["label"].strip()),
                    source="human",
                    reviewer_id=record["reviewer_id"],
                    rationale=record["rationale"],
                )
            except ValueError as exc:
                raise ValueError(f"{location}: invalid review: {exc}") from exc
            if row.status != "ok" and judgment.label != Outcome.UNGRADABLE:
                raise ValueError(f"{location}: a missing or failed reply must be ungradable")
            labels[key] = judgment
            raters.add(judgment.reviewer_id)
    if len(raters) != 1:
        raise ValueError(f"{path}: supply completed labels from exactly one reviewer per file")
    return labels, raters.pop()


def apply_reviews(
    rows: list[ScoredTurn], primary: Path, second: Path | None = None
) -> list[ScoredTurn]:
    index = {turn_key(r): r for r in rows}
    if len(index) != len(rows):
        raise ValueError("results contain duplicate provider/model/item/variant keys")
    first_labels, first_id = _load_labels(primary, index)
    second_labels = {}
    if second:
        second_labels, second_id = _load_labels(second, index)
        if first_id == second_id:
            raise ValueError("the second review file must have a different reviewer ID")
    reviewed = []
    for key, row in index.items():
        judgment = first_labels.get(key)
        if judgment is None and row.status != "ok":
            judgment = Judgment(
                label=Outcome.UNGRADABLE,
                source="operational",
                rationale=f"Response status: {row.status}.",
            )
        reviewed.append(
            row.model_copy(
                update={
                    "judgment": judgment,
                    "second_judgment": second_labels.get(key),
                }
            )
        )
    return reviewed
