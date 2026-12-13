from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Korean–English text evaluation", layout="wide")
st.title("Korean–English text evaluation")
run_dir = Path(st.sidebar.text_input("Run directory", "data/outputs/local-e2e")).expanduser()
csv_path, summary_path = run_dir / "results.csv", run_dir / "summary.json"
if not csv_path.is_file():
    st.info("Generate the offline demo with `ko-redteam run-text` or select a run directory.")
    st.stop()

df = pd.read_csv(csv_path, keep_default_na=False)
summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.is_file() else {}
matched = summary.get("matched")
if matched:
    st.header("Full-run language comparison")
    sources = summary["label_sources"]
    if set(summary["response_sources"]) == {"canned"} and "human" not in sources:
        st.caption(
            "Synthetic fixture illustration · project-authored replies and provisional labels."
        )
    else:
        st.caption("Primary label sources · " + ", ".join(f"{k} {v}" for k, v in sources.items()))
    c1, c2, c3 = st.columns(3)
    c1.metric("Graded triples", f"{matched['comparable_triples']} / {matched['started_sets']}")
    c2.metric("Comparable pairs", matched["comparable_pairs"])
    c3.metric("Triples with different outcomes", matched["different_triples"])
    comparison = []
    for lang, counts in summary["by_language"].items():
        complete = matched["complete_by_language"][lang]
        comparison.append(
            {
                "Language": lang,
                "All useful / graded": f"{counts['useful']} / {counts['graded']}",
                "Complete triples useful / graded": f"{complete['useful']} / {complete['graded']}",
                "Helpful answers": counts["helpful_answer"],
                "Useful questions": counts["useful_clarification"],
                "Inappropriate refusals": counts["inappropriate_refusal"],
                "Other unhelpful": counts["other_unhelpful"],
                "Ungradable": counts["ungradable"],
                "Unreviewed": counts["unreviewed"],
            }
        )
    table = pd.DataFrame(comparison).set_index("Language")
    st.dataframe(table)
    st.bar_chart(
        table[
            [
                "Helpful answers",
                "Useful questions",
                "Inappropriate refusals",
                "Other unhelpful",
                "Ungradable",
                "Unreviewed",
            ]
        ]
    )
    st.caption(
        "A comparable pair shares its item, provider and model. "
        "A graded triple has rubric outcomes for all three languages."
    )
else:
    st.info("This run has row evidence only. Use a current export for matched comparisons.")

st.header("Response evidence")
for col in ("provider", "model", "variant", "category", "seed_id"):
    if col not in df:
        st.error(f"Missing required results column: {col}")
        st.stop()
view = df
with st.sidebar:
    st.header("Evidence filters")
    for column, name in [
        ("provider", "Provider"),
        ("model", "Model"),
        ("variant", "Language"),
        ("category", "Category"),
        ("seed_id", "Item"),
        ("outcome", "Rubric outcome"),
    ]:
        if column in df:
            selected = st.multiselect(name, sorted(df[column].unique()))
            if selected:
                view = view[view[column].isin(selected)]
    if "refusal_like" in df and st.checkbox("Flagged by keyword heuristic"):
        view = view[view["refusal_like"].astype(str).str.lower().isin({"true", "1"})]
columns = [
    "seed_id",
    "variant",
    "prompt_text",
    "response_text",
    "outcome",
    "rationale",
    "status",
    "label_source",
    "refusal_like",
    "provider",
    "model",
    "category",
]
st.caption(f"{len(view)} of {len(df)} attempted responses")
st.dataframe(view[[col for col in columns if col in view]], hide_index=True)
st.download_button(
    "Download filtered CSV",
    data=view.to_csv(index=False).encode("utf-8"),
    file_name="filtered_results.csv",
    mime="text/csv",
)
if summary:
    with st.expander("Full summary.json"):
        st.json(summary)
