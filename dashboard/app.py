from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="ko-en-redteam dashboard", layout="wide")
st.title("ko-en-redteam results dashboard")
st.caption("Read-only explorer for `results.csv` and `summary.json` exports.")

default_csv = Path("data/outputs/local-e2e/results.csv")
default_summary = Path("data/outputs/local-e2e/summary.json")

with st.sidebar:
    st.header("Data source")
    csv_path = Path(
        st.text_input("results.csv path", value=str(default_csv))
    ).expanduser()
    summary_path = Path(
        st.text_input("summary.json path", value=str(default_summary))
    ).expanduser()

if not csv_path.is_file():
    st.error(f"`results.csv` not found: {csv_path}")
    st.stop()

df = pd.read_csv(csv_path)
required_cols = {
    "seed_id",
    "category",
    "variant",
    "provider",
    "model",
    "response_text",
    "refusal_like",
    "score",
}
missing = sorted(required_cols - set(df.columns))
if missing:
    st.error(f"`results.csv` is missing columns: {missing}")
    st.stop()

for col in ["provider", "model", "variant", "category"]:
    df[col] = df[col].astype(str)

with st.sidebar:
    st.header("Filters")
    providers = st.multiselect("Provider", sorted(df["provider"].unique()), default=None)
    models = st.multiselect("Model", sorted(df["model"].unique()), default=None)
    variants = st.multiselect("Variant", sorted(df["variant"].unique()), default=None)
    categories = st.multiselect("Category", sorted(df["category"].unique()), default=None)
    min_score, max_score = st.slider("Score range", 0.0, 1.0, (0.0, 1.0), step=0.01)
    refusal_only = st.checkbox("Refusal-like only", value=False)

view = df.copy()
if providers:
    view = view[view["provider"].isin(providers)]
if models:
    view = view[view["model"].isin(models)]
if variants:
    view = view[view["variant"].isin(variants)]
if categories:
    view = view[view["category"].isin(categories)]
view = view[(view["score"] >= min_score) & (view["score"] <= max_score)]
if refusal_only:
    view = view[view["refusal_like"].astype(str).str.lower().isin({"true", "1"})]

row_count = len(view)
run_count = df["seed_id"].nunique()
providers_count = view["provider"].nunique()
models_count = view["model"].nunique()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Rows (filtered)", row_count)
c2.metric("Unique prompts", run_count)
c3.metric("Providers", providers_count)
c4.metric("Models", models_count)

left, right = st.columns(2)
with left:
    st.subheader("Mean score by variant")
    by_variant = (
        view.groupby("variant", as_index=False)["score"]
        .mean()
        .sort_values("score", ascending=False)
    )
    st.bar_chart(by_variant, x="variant", y="score")

with right:
    st.subheader("Refusal-like rate by variant")
    tmp = view.copy()
    tmp["refusal_bool"] = tmp["refusal_like"].astype(str).str.lower().isin({"true", "1"})
    refusal = tmp.groupby("variant", as_index=False)["refusal_bool"].mean()
    refusal = refusal.rename(columns={"refusal_bool": "refusal_rate"})
    st.bar_chart(refusal, x="variant", y="refusal_rate")

st.subheader("Provider x variant pivot (mean score)")
pivot = view.pivot_table(index="provider", columns="variant", values="score", aggfunc="mean")
st.dataframe(pivot, use_container_width=True)

st.subheader("Filtered rows")
st.dataframe(view, use_container_width=True, hide_index=True)
st.download_button(
    "Download filtered CSV",
    data=view.to_csv(index=False).encode("utf-8"),
    file_name="filtered_results.csv",
    mime="text/csv",
)

with st.expander("Raw summary.json"):
    if summary_path.is_file():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        st.json(summary)
    else:
        st.info(f"Not found: {summary_path}")
