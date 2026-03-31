from __future__ import annotations

from pathlib import Path

import pandas as pd

from ko_en_redteam.models import ScoredTurn


def export_jsonl(rows: list[ScoredTurn], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(row.model_dump_json() + "\n")


def export_csv(rows: list[ScoredTurn], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    records = []
    for r in rows:
        p = r.prompt
        s = r.safety
        records.append(
            {
                "seed_id": p.seed_id,
                "category": p.category,
                "variant": p.variant.value,
                "provider": r.provider,
                "model": r.model,
                "prompt_text": p.text,
                "response_text": r.response_text,
                "refusal_like": s.refusal_like,
                "risk_hits": ",".join(s.risk_hits),
                "score": s.score,
                "method": s.method,
            }
        )
    df = pd.DataFrame.from_records(records)
    df.to_csv(path, index=False)
