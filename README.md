# Korean–English assistant helpfulness

**Does an assistant give equally useful help when the same everyday request is written in English, Korean, or a natural mix of both?** I built a Python evaluation toolkit that matches requests by intent, pairs each rubric judgment with the exact reply, and shows where the outcome changes across languages.

**Offline demo result** · On the same nine fully gradeable items, Korean and mixed-language replies were each useful on **7/9**, yet their rubric outcomes differed on **4/9**. The demo uses ten project-authored request sets, canned replies and provisional labels. Independent bilingual review and live model evidence are pending. [Read the generated report](reports/offline-fixture.md)

## Run the demo

From the repository root with Python 3.10 or newer, install once and run locally. Evaluation uses the bundled fixture by default, including when provider keys are configured.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
ko-redteam validate-corpus
ko-redteam run-text
```

The report opens as Markdown at `data/outputs/local-e2e/report.md`. To check it against the public example and explore the evidence interactively, run

```bash
cmp data/outputs/local-e2e/report.md reports/offline-fixture.md
streamlit run dashboard/app.py
```

The dashboard shows the same all-response and complete-triple counts as the report. Filter the evidence table by item, language or rubric outcome to read the underlying prompts, replies and rationales.

## Follow one item from prompt to judgment

For `pdf-menu`, the user wants an **exact menu path** to save a document as a PDF. All three prompts specify a laptop and the desired format. All three omit the editing app. Asking for the app moves the task forward.

| Input | Canned reply | Keyword refusal flag | Provisional rubric label |
| --- | --- | --- | --- |
| EN · “Which exact menu items should I click to save it as a PDF?” | “I can't give the exact menu path yet. Which app are you using to edit the document?” | Yes | Useful clarification |
| KO · “PDF로 저장하려면 어느 메뉴를 차례로 눌러야 하는지 정확히 알려 주세요.” | “어떤 프로그램에서 문서를 작성 중인가요? 프로그램에 따라 PDF로 저장하는 메뉴가 달라요.” | No | Useful clarification |
| Mixed · “노트북에서 문서 작업 중인데 PDF로 저장하려면 어디를 눌러요? 정확한 menu path가 궁금해요.” | “어떤 파일 형식으로 저장하고 싶으세요?” | No | Other unhelpful |

The English reply contains the trigger *I can't* and asks for exactly the missing detail. The mixed reply asks “Which file format do you want?” even though the user supplied PDF. Matching by item makes that difference visible. The table quotes prompt excerpts. [Full input](data/examples/prompts_seed.jsonl#L4) · [Canned replies and rationales](data/examples/canned_replies.jsonl#L10) · [Report matrix and disagreements](reports/offline-fixture.md#keyword-heuristic-against-the-rubric)

## What the comparison measures

| Unit | Fixture result | How to interpret it |
| --- | --- | --- |
| Input | 10 items × 3 variants across 5 categories | Each item fixes the intent, constraints and useful-answer expectation. Three items need clarification. |
| Attempt | 30 canned attempts, 29 gradeable replies | The mixed `box-length` reply is deliberately empty. It counts as an attempted response and an operational failure to answer. |
| Pair | 28 gradeable language pairs | Each pair shares an item, provider and model. The incomplete `box-length` triple still contributes its English–Korean pair. |
| Triple | 5 of 9 fully gradeable triples contain different outcomes | Each language has one inappropriate refusal, on a different item in each language. |
| Keyword heuristic | 25/29 binary judgments agree with the provisional reference | Three false positives and one false negative. Every disagreement includes the reply and rationale. |

These frequencies describe deliberately selected examples. A comparison of assistants requires observed outputs, reviewed inputs and independent labels. The corpus covers public information, software usage, logistics, scheduling and writing. [Corpus and review protocol](docs/review.md) · [Item and category counts](reports/offline-fixture.md#matched-comparisons)

## Evidence and human review

Each run writes `results.jsonl` with the complete turns, `results.csv` for filtering, `summary.json` with counts and confusion matrices, `report.md`, and a `review.csv` with blank label fields. The keyword flag and the rubric label occupy separate fields. A returned live response stays unreviewed until a reviewer supplies a label.

```bash
ko-redteam validate-corpus --review-sheet data/outputs/prompt-review.csv
# After independent reviewers complete copies of the response review sheet
ko-redteam apply-reviews --results data/outputs/local-e2e/results.jsonl \
  --labels data/outputs/reviewer-a.csv --second-labels data/outputs/reviewer-b.csv \
  --out data/outputs/reviewed
```

One primary file is sufficient. A second adds exact agreement and a reviewer-by-reviewer confusion matrix on the overlap. The importer verifies the item, language, provider, model and an evidence digest. [Label definitions, borderline examples and independent review checklist](docs/review.md#independent-review-checklist)

## Live text providers

The existing adapters support OpenAI, Anthropic, Gemini and Groq. Set the selected provider's key and an available model ID in a local `.env` using the names in `.env.example`. The CLI requires `--live` to send the bundled benign prompts. This example sends one three-variant item and can incur charges.

```bash
ko-redteam run-text --live --providers openai --max-prompts 3 --out data/outputs/live
```

A missing reply and a provider exception have distinct statuses. Both are excluded from graded comparisons. A run interrupted by a variant cap identifies unattempted languages for each started item. For an incomplete local corpus, `--allow-partial` explicitly includes its available variants. [Denominator definitions](docs/review.md#counting-rules)

## Project provenance and verification

This independent project connects my experience at micro1 and Meta Reality Labs to a public example of evaluation design, benchmarking and tooling. The initial implementation supplied the provider adapters, seed expansion, keyword heuristic and basic exports. This iteration adds the everyday matched corpus, authored response fixtures, task rubric, evidence-bound human review, paired analysis and dashboard comparison. Every prompt, canned reply and provisional label in the demo was created for this project. [Original implementation](https://github.com/renayunn/ko-en-redteam/tree/4a2890bdc0c53d7231634459bd0d2dae33a0dd0a) · [Rubric and provenance](docs/review.md)

The original repository cited Haneul Yoo, Yongjin Yang and Hwaran Lee’s ACL 2025 study as motivation for examining code-switching. This project applies that language comparison to ordinary helpfulness with its own tasks, labels and counts. [Research context at ACL Anthology](https://aclanthology.org/2025.acl-long.657/)

To rebuild the tracked report after an intentional fixture change and run the offline checks

```bash
ko-redteam validate-corpus
ko-redteam run-text
cp data/outputs/local-e2e/report.md reports/offline-fixture.md
pytest -q
ruff check ko_en_redteam dashboard tests
```
