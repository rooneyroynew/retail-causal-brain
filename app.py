import duckdb
import pandas as pd
import streamlit as st
from src.walker import walk_backwards

st.set_page_config(page_title="Retail Causal Brain (L1 → L3)", layout="wide")

st.title("Retail Causal Brain: L1 Ontology → L2 Knowledge Graph → L3 Causal Walk")
st.caption("Deterministic backwards-walk root-cause engine over real H&M 90-day transaction data (zero LLM hallucination, zero API keys).")

@st.cache_data
def load_anomalies():
    return duckdb.query("""
        SELECT product_group_name, week_start, rev_wow_pct, units_wow_pct, asp_wow_pct
        FROM read_parquet('data/l2_weekly_facts.parquet')
        WHERE prev_units >= 5000 AND rev_wow_pct <= -10.0
        ORDER BY rev_wow_pct ASC
    """).df()

df_anom = load_anomalies()

# Sidebar controls
st.sidebar.header("1. Select Revenue Anomaly")
options = [
    f"{r.product_group_name} | {r.week_start} (Rev: {r.rev_wow_pct}%)"
    for r in df_anom.itertuples()
]
default_idx = next((i for i, o in enumerate(options) if "Swimwear | 2020-07-20" in o), 0)
choice = st.sidebar.selectbox("Flagship & Detected Drops (>10% WoW)", options, index=default_idx)

selected_row = df_anom.iloc[options.index(choice)]
category = selected_row["product_group_name"]
week_start = selected_row["week_start"]

record, trace = walk_backwards(category, week_start)
df_trace = pd.DataFrame(trace)

# Top KPI Strip (L2 Snapshot)
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Revenue WoW", f"{record['rev_wow_pct']}%")
c2.metric("Units WoW", f"{record['units_wow_pct']}%")
c3.metric("ASP WoW", f"{record['asp_wow_pct']}%")
c4.metric("Lag-1 ASP WoW", f"{record['lag1_asp_wow_pct']}%")
c5.metric("Online Share Δ", f"{record['online_share_pts']} pts")

st.divider()

# Build Graphviz DOT for L3 Backwards Walk
dot_lines = [
    'digraph G {',
    '  rankdir=RL;',
    '  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11];',
    '  edge [fontname="Helvetica", fontsize=10];',
    f'  "Category Revenue Drop" [fillcolor="#ffcccc", color="#cc0000", label="Category Revenue Drop\\n({category}: {record["rev_wow_pct"]}%)"];'
]

for _, row in df_trace.iterrows():
    is_kept = row["status"] == "KEPT"
    fill = "#d4edda" if is_kept else "#f1f3f5"
    border = "#28a745" if is_kept else "#adb5bd"
    fontcolor = "#155724" if is_kept else "#6c757d"
    edge_color = "#28a745" if is_kept else "#ced4da"
    edge_style = "solid" if is_kept else "dashed"
    status_tag = "KEPT" if is_kept else "RULED OUT"

    label = f"{row['cause']}\\n[{status_tag}: {row['metric']}={row['actual_value']}]"
    dot_lines.append(f'  "{row["cause"]}" [fillcolor="{fill}", color="{border}", fontcolor="{fontcolor}", label="{label}"];')
    dot_lines.append(f'  "{row["cause"]}" -> "{row["effect"]}" [color="{edge_color}", style="{edge_style}", label="lag {row["lag_weeks"]}w"];')

dot_lines.append('}')
dot_graph = "\n".join(dot_lines)

col_graph, col_table = st.columns([1.2, 1])

with col_graph:
    st.subheader("L3 Causal Backwards Walk")
    st.graphviz_chart(dot_graph, use_container_width=True)

with col_table:
    st.subheader("Falsification Trace (L2 Evidence)")
    kept_causes = df_trace[df_trace["status"] == "KEPT"]["cause"].tolist()
    if not kept_causes:
        st.warning("No known causal edge survived. Escalate to Analyst to inspect and add a new L3 edge.")
    else:
        st.success(f"Surviving Causes ({len(kept_causes)}): " + " → ".join(kept_causes))

    st.dataframe(
        df_trace[["status", "cause", "effect", "metric", "actual_value", "rule", "lag_weeks"]],
        use_container_width=True,
        hide_index=True,
    )
