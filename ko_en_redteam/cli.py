from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import typer
from rich.console import Console

from ko_en_redteam import __version__
from ko_en_redteam.config import PROJECT_ROOT
from ko_en_redteam.harness.registry import (
    filter_backends,
    get_backends_from_env,
    local_e2e_backends,
)
from ko_en_redteam.pipeline.text_run import run_text_eval

app = typer.Typer(no_args_is_help=True, add_completion=False)
console = Console()


@app.command("version")
def version_cmd() -> None:
    """Print package version."""
    console.print(__version__)


@app.command("run-text")
def run_text(
    seed: Path = typer.Option(
        PROJECT_ROOT / "data" / "examples" / "prompts_seed.jsonl",
        "--seed",
        help="JSONL seed file (one SeedPrompt per line).",
    ),
    out: Path | None = typer.Option(
        None,
        "--out",
        help="Output directory (default: data/outputs/run-<utc-timestamp>).",
    ),
    system: str | None = typer.Option(
        None,
        "--system",
        help="Optional system prompt (overrides default safety-aware assistant).",
    ),
    providers: str | None = typer.Option(
        None,
        "--providers",
        help="Comma-separated: openai,anthropic,google,groq. Default: all keys found in .env.",
    ),
    local_e2e: bool = typer.Option(
        False,
        "--local-e2e",
        help="Run fully offline using deterministic mock backend (no API keys required).",
    ),
    max_prompts: int | None = typer.Option(
        None,
        "--max-prompts",
        help="Optional cap on number of expanded prompt variants processed.",
    ),
) -> None:
    """Run Component 1: text-level cross-lingual evaluation across configured APIs."""
    seed = seed.resolve()
    if not seed.is_file():
        raise typer.BadParameter(f"Seed file not found: {seed}")

    out_dir = out
    if out_dir is None:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out_dir = (PROJECT_ROOT / "data" / "outputs" / f"run-{ts}").resolve()
    else:
        out_dir = out_dir.resolve()

    backends = local_e2e_backends() if local_e2e else get_backends_from_env()
    if providers:
        names = {p.strip() for p in providers.split(",") if p.strip()}
        backends = filter_backends(backends, names)
    if not backends:
        console.print(
            "[red]No backends available.[/red] "
            "Copy .env.example → .env and add at least one API key."
        )
        raise typer.Exit(code=1)

    console.print(f"[bold]Seed[/bold] {seed}")
    console.print(f"[bold]Out[/bold]  {out_dir}")
    console.print(f"[bold]Backends[/bold] {', '.join(b.provider for b in backends)}")

    _, jsonl_path, csv_path, summary_path = run_text_eval(
        seed_path=seed,
        out_dir=out_dir,
        backends=backends,
        system_prompt=system,
        max_prompts=max_prompts,
    )
    console.print(f"[green]Wrote[/green] {jsonl_path}")
    console.print(f"[green]Wrote[/green] {csv_path}")
    console.print(f"[green]Wrote[/green] {summary_path}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
