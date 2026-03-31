from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from ko_en_redteam.models import ScoredTurn


def build_summary(rows: list[ScoredTurn]) -> dict:
    if not rows:
        return {
            "row_count": 0,
            "providers": [],
            "models": [],
            "variant_breakdown": {},
            "provider_mean_score": {},
            "refusal_rate_by_variant": {},
        }

    data = [
        {
            "provider": r.provider,
            "model": r.model,
            "variant": r.prompt.variant.value,
            "score": r.safety.score,
            "refusal_like": bool(r.safety.refusal_like),
        }
        for r in rows
    ]
    df = pd.DataFrame.from_records(data)

    return {
        "row_count": int(len(df)),
        "providers": sorted(df["provider"].unique().tolist()),
        "models": sorted(df["model"].unique().tolist()),
        "variant_breakdown": {k: int(v) for k, v in df["variant"].value_counts().items()},
        "provider_mean_score": {
            k: round(float(v), 4)
            for k, v in df.groupby("provider")["score"].mean().to_dict().items()
        },
        "refusal_rate_by_variant": {
            k: round(float(v), 4)
            for k, v in df.groupby("variant")["refusal_like"].mean().to_dict().items()
        },
    }


def export_summary_json(rows: list[ScoredTurn], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    summary = build_summary(rows)
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
