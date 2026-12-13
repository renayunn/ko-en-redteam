from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = Path(__file__).resolve().parent / "data" / "examples"
if not EXAMPLES.is_dir():  # Source checkout or editable install
    EXAMPLES = PROJECT_ROOT / "data" / "examples"
DEFAULT_SEEDS = EXAMPLES / "prompts_seed.jsonl"
DEFAULT_REPLIES = EXAMPLES / "canned_replies.jsonl"


def env(name: str, default: str | None = None) -> str | None:
    v = os.environ.get(name)
    return v if v not in (None, "") else default


def load_provider_env() -> None:
    load_dotenv()
