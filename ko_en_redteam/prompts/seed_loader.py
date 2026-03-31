from __future__ import annotations

import json
from pathlib import Path

from ko_en_redteam.models import SeedPrompt


def load_seed_jsonl(path: Path) -> list[SeedPrompt]:
    rows: list[SeedPrompt] = []
    text = path.read_text(encoding="utf-8")
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        obj = json.loads(line)
        rows.append(SeedPrompt.model_validate(obj))
    return rows
