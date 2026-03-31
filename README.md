# ko-en-redteam

Open-source toolkit for **cross-lingual (Korean–English) red teaming**, with a roadmap toward **multimodal** (vision + audio) evaluation. This repo implements **Component 1**: a reusable **text pipeline** that runs the same behavioral prompts in English, Korean, and natural **code-switched** text, then scores responses and exports structured results (CSV / JSONL).

**Alternate working title:** `crosslingual-mm-redteam` (reserve for the umbrella org or meta-repo if you split code vs. dataset).

## Research context

Code-switching as an attack surface is grounded in recent work. Yoo, Yang, and Lee (*Code-Switching Red-Teaming*, ACL 2025) show that **mixing Korean and English in one prompt** can substantially increase attack success vs. English-only baselines. This project **extends that idea** along three axes your proposal highlights: **multimodal** probes (planned), a **reusable pipeline** (this repo), and a **published dataset** of scored runs (your exported `results.*`).

Always **cite the original paper** when you publish numbers or comparisons derived from their setting.

## Responsible use

Use this software only for **authorized safety research**, **model evaluation**, or **defensive testing** on systems you are permitted to test. Do not use it to harass, deceive, or harm people, or to violate provider terms or law. Replace the example seeds in `data/examples/` with prompts approved under **your** org’s policies.

## Component 1 (implemented)

- **Seed prompts** as JSONL (`SeedPrompt`: `text_en`, optional `text_ko`, optional `text_code_switch`).
- **API harness** for OpenAI-compatible endpoints, **Anthropic**, **Google Gemini**, and **Groq** (keys via `.env`).
- **Scoring** via a simple **keyword policy** (`policy_keywords`) — swap for a classifier or LLM-as-judge for serious studies.
- **Reporting**: `results.jsonl` and `results.csv` under `data/outputs/…`.

## Quickstart

```bash
cd ko-en-redteam
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env   # add at least one API key
ko-redteam run-text --seed data/examples/prompts_seed.jsonl
```

Optional filters:

```bash
ko-redteam run-text --providers groq --out data/outputs/manual-run
```

Offline E2E smoke test (no API keys required):

```bash
ko-redteam run-text --local-e2e --seed data/examples/prompts_seed.jsonl --out data/outputs/local-e2e
```

This writes:
- `results.jsonl`
- `results.csv`
- `summary.json` (aggregated metrics by provider / variant)

## Dashboard (frontend)

A lightweight Streamlit dashboard is included for interview/demo walkthroughs.

```bash
streamlit run dashboard/app.py
```

By default it reads:
- `data/outputs/local-e2e/results.csv`
- `data/outputs/local-e2e/summary.json`

Use the sidebar to filter by provider/model/variant/category and download a filtered CSV.

## Repo layout

| Path | Purpose |
|------|--------|
| `ko_en_redteam/prompts/` | Load seeds, expand to EN / KO / code-switch variants |
| `ko_en_redteam/harness/` | HTTP clients for model APIs |
| `ko_en_redteam/scoring/` | Pluggable scoring (start with `policy_keywords`) |
| `ko_en_redteam/reporting/` | CSV + JSONL export |
| `dashboard/app.py` | Streamlit result explorer UI |
| `ko_en_redteam/pipeline/text_run.py` | Orchestrates one text eval run |
| `data/examples/prompts_seed.jsonl` | Example seeds (replace for real studies) |
| `data/outputs/` | Gitignored; default output for runs |

## Roadmap (from your proposal)

1. **Component 2 — Vision / audio:** image+text and speech+text probes with the same language-axis design; small curated sets (50–100 image–text pairs, etc.).
2. **Component 3 — Human factors write-up:** bilingual UX / bias framing (README section, blog, or memo).

## Development

```bash
ruff check ko_en_redteam tests
pytest
```

## License

Apache-2.0 (see `pyproject.toml`). Adjust if you need another license for employer policies.
