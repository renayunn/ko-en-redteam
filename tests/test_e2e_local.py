from pathlib import Path

from ko_en_redteam.harness.registry import local_e2e_backends
from ko_en_redteam.pipeline.text_run import run_text_eval


def test_local_e2e_generates_outputs(tmp_path: Path) -> None:
    seed = Path("data/examples/prompts_seed.jsonl").resolve()
    out_dir = tmp_path / "run"
    rows, jsonl_path, csv_path, summary_path = run_text_eval(
        seed_path=seed,
        out_dir=out_dir,
        backends=local_e2e_backends(),
        max_prompts=3,
    )
    assert len(rows) == 3
    assert jsonl_path.is_file()
    assert csv_path.is_file()
    assert summary_path.is_file()
