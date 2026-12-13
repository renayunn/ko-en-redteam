from __future__ import annotations

import csv
import json
from pathlib import Path

from ko_en_redteam.models import ScoredTurn
from ko_en_redteam.reporting.markdown import render_report
from ko_en_redteam.reporting.summary import build_summary
from ko_en_redteam.scoring.reviews import evidence_id, export_review_sheet


def export_jsonl(rows: list[ScoredTurn], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(row.model_dump_json() + "\n")


def export_csv(rows: list[ScoredTurn], path: Path) -> None:
    fields = [
        "seed_id",
        "category",
        "variant",
        "provider",
        "model",
        "prompt_text",
        "response_text",
        "status",
        "error_type",
        "response_source",
        "outcome",
        "label_source",
        "rationale",
        "reviewer_id",
        "refusal_like",
        "risk_hits",
        "score",
        "method",
        "evidence_id",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            p, s, j = row.prompt, row.safety, row.judgment
            writer.writerow(
                {
                    "seed_id": p.seed_id,
                    "category": p.category,
                    "variant": p.variant.value,
                    "provider": row.provider,
                    "model": row.model,
                    "prompt_text": p.text,
                    "response_text": row.response_text,
                    "status": row.status,
                    "error_type": row.error_type,
                    "response_source": row.response_source,
                    "outcome": row.outcome,
                    "label_source": j.source if j else "unreviewed",
                    "rationale": j.rationale if j else None,
                    "reviewer_id": j.reviewer_id if j else None,
                    "refusal_like": s.refusal_like if s else None,
                    "risk_hits": ",".join(s.risk_hits) if s else None,
                    "score": s.score if s else None,
                    "method": s.method if s else None,
                    "evidence_id": evidence_id(row),
                }
            )


def write_run(rows: list[ScoredTurn], out_dir: Path) -> tuple[Path, Path, Path]:
    summary = build_summary(rows)
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl, csv_path, summary_path = (
        out_dir / name for name in ("results.jsonl", "results.csv", "summary.json")
    )
    export_jsonl(rows, jsonl)
    export_csv(rows, csv_path)
    export_review_sheet(rows, out_dir / "review.csv")
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "report.md").write_text(render_report(summary), encoding="utf-8")
    return jsonl, csv_path, summary_path
