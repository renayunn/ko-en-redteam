from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import typer

from ko_en_redteam import __version__
from ko_en_redteam.config import DEFAULT_REPLIES, DEFAULT_SEEDS
from ko_en_redteam.harness.mock_client import MockChatBackend
from ko_en_redteam.harness.registry import (
    filter_backends,
    get_backends_from_env,
    local_e2e_backends,
)
from ko_en_redteam.models import LanguageVariant, ScoredTurn
from ko_en_redteam.pipeline.text_run import run_text_eval
from ko_en_redteam.prompts.seed_loader import load_seed_jsonl, write_prompt_sheet
from ko_en_redteam.records import read_jsonl
from ko_en_redteam.reporting.export import write_run
from ko_en_redteam.scoring.reviews import apply_reviews

app = typer.Typer(
    help="Evaluate helpfulness on matched benign English, Korean and mixed-language text requests.",
    no_args_is_help=True,
    add_completion=False,
)


@app.command("version")
def version_cmd() -> None:
    """Print the package version."""
    typer.echo(__version__)


@app.command("validate-corpus")
def validate_corpus(
    seed: Path = typer.Option(
        DEFAULT_SEEDS, help="One item with named language variants per line."
    ),
    fixtures: Path | None = typer.Option(None, help="Check canned replies against the input set."),
    allow_partial: bool = typer.Option(False, help="Accept and count incomplete input sets."),
    review_sheet: Path | None = typer.Option(None, help="Write a side-by-side prompt review CSV."),
) -> None:
    """Validate language sets, intent, expectations, provenance and any supplied canned labels."""
    try:
        seeds = load_seed_jsonl(seed, allow_partial=allow_partial, require_metadata=True)
        if fixtures is None and seed.resolve() == DEFAULT_SEEDS.resolve():
            fixtures = DEFAULT_REPLIES
        if fixtures is not None:
            MockChatBackend(fixture_path=fixtures).validate_against(seeds)
        if review_sheet is not None:
            write_prompt_sheet(seeds, review_sheet)
    except (OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    complete = sum(len(s.texts()) == len(LanguageVariant) for s in seeds)
    variants = sum(len(s.texts()) for s in seeds)
    typer.echo(
        f"{len(seeds)} items, {complete} complete, {len(seeds) - complete} partial, "
        f"{variants} variants."
    )


@app.command("run-text")
def run_text(
    seed: Path = typer.Option(DEFAULT_SEEDS, help="Benign text corpus in JSONL format."),
    out: Path | None = typer.Option(
        None, help="Output directory. Offline default is data/outputs/local-e2e."
    ),
    system: str | None = typer.Option(None, help="Override the live provider system prompt."),
    providers: str | None = typer.Option(None, help="Comma-separated provider names to include."),
    local_e2e: bool = typer.Option(
        False, "--local-e2e", help="Explicitly select the offline demo."
    ),
    live: bool = typer.Option(
        False,
        "--live",
        help="Send the bundled benign requests to configured "
        "providers. This may incur API charges.",
    ),
    fixtures: Path | None = typer.Option(
        None,
        help="Offline canned response and provisional label "
        "JSONL. Defaults to the bundled fixture.",
    ),
    max_prompts: int | None = typer.Option(
        None, min=0, help="Cap the number of expanded variants."
    ),
    allow_partial: bool = typer.Option(False, help="Include available variants of partial seeds."),
) -> None:
    """Replay the offline fixture and export evidence, comparisons and a blind review sheet."""
    if live and (local_e2e or fixtures is not None or seed.resolve() != DEFAULT_SEEDS.resolve()):
        raise typer.BadParameter("--live uses the bundled benign corpus without offline options.")
    if out is None:
        name = (
            "run-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") if live else "local-e2e"
        )
        out = Path("data/outputs") / name
    try:
        backends = (
            get_backends_from_env() if live else local_e2e_backends(fixtures or DEFAULT_REPLIES)
        )
        if providers:
            backends = filter_backends(backends, set(providers.split(",")))
        if not backends:
            raise ValueError(
                "No matching backends. The offline provider is mock. For --live "
                "configure a selected provider in .env."
            )
        rows, _, _, _ = run_text_eval(
            seed_path=seed,
            out_dir=out,
            backends=backends,
            system_prompt=system,
            max_prompts=max_prompts,
            allow_partial=allow_partial,
        )
    except (OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(f"{len(rows)} attempted responses. Report: {out / 'report.md'}")


@app.command("apply-reviews")
def review_results(
    results: Path = typer.Option(..., help="Existing results.jsonl from an evaluation."),
    labels: Path = typer.Option(..., help="Completed primary review CSV, one reviewer per file."),
    second_labels: Path | None = typer.Option(None, help="Optional independent second review CSV."),
    out: Path = typer.Option(..., help="Separate directory for the reviewed run."),
) -> None:
    """Re-score saved evidence with human labels and report reviewer agreement on the overlap."""
    if out.resolve() == results.resolve().parent:
        raise typer.BadParameter("Choose a separate output directory to preserve the source run.")
    try:
        rows = list(read_jsonl(results, ScoredTurn))
        reviewed = apply_reviews(rows, labels, second_labels)
        write_run(reviewed, out)
    except (OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(f"Reviewed report: {out / 'report.md'}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
