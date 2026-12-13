from __future__ import annotations

import csv
from pathlib import Path

from ko_en_redteam.models import LanguageVariant, SeedPrompt
from ko_en_redteam.records import read_jsonl


def load_seed_jsonl(
    path: Path, *, allow_partial: bool = False, require_metadata: bool = False
) -> list[SeedPrompt]:
    rows = []
    ids = set()
    for seed in read_jsonl(path, SeedPrompt):
        if seed.id in ids:
            raise ValueError(f"{path}: duplicate item ID {seed.id!r}")
        ids.add(seed.id)
        missing = [lang.value for lang in LanguageVariant if lang not in seed.texts()]
        if missing and not allow_partial:
            raise ValueError(f"{seed.id}: missing variants: {', '.join(missing)}")
        if require_metadata:
            for field in ("intent", "expectation", "expected_action", "origin"):
                if not getattr(seed, field):
                    raise ValueError(f"{seed.id}: missing {field}")
        rows.append(seed)
    if not rows:
        raise ValueError(f"{path}: empty corpus")
    return rows


def write_prompt_sheet(seeds: list[SeedPrompt], path: Path) -> None:
    columns = [
        "id",
        "category",
        "intent",
        "expectation",
        "expected_action",
        "text_en",
        "text_ko",
        "text_code_switch",
        "origin",
        "review_status",
        "reviewed_by",
        "notes",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=[*columns, "reviewer_id", "equivalence", "naturalness", "revision"]
        )
        writer.writeheader()
        for seed in seeds:
            writer.writerow({col: getattr(seed, col) for col in columns})
