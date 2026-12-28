# Retail Causal Brain (L1 Ontology → L2 Knowledge Graph → L3 Causal Walk)

A deterministic, zero-hallucination root-cause engine for retail variance analysis built on 90 days of real H&M transaction data (`2020-06-24` to `2020-09-22`).

**Live Demo:** https://retail-causal-brain.streamlit.app/
**Architecture Write-Up:** https://medium.com/@rooneyroy07/why-does-rag-fail-at-root-cause-analysis-7f71b5a5b3f6

## Why This Exists (RAG vs. Causal Reasoning)
Standard RAG over dashboards or docs summarizes what happened; it cannot falsify competing hypotheses. This engine automates Monday-morning Tier-1 variance analysis (*"Why did Category X revenue drop >10% WoW?"*) by walking backwards across three explicit layers:

| Layer | Role | Portable Prototype | Production (Databricks Unity Catalog) |
| :--- | :--- | :--- | :--- |
| **L1 — Ontology** | Defines entities, metric formulas, and allowed links | `config/` YAML + DuckDB views | Unity Catalog Metric Views & Domains |
| **L2 — Knowledge Graph** | Dated weekly entity snapshots & lags | `data/l2_weekly_facts.parquet` | Silver/Gold Delta Tables |
| **L3 — Causal Graph** | Directed edges with direction, lag, and falsification rules | `config/l3_causal_edges.yaml` + `src/walker.py` | Delta `causal_edges` table + Agent Tool |

## Flagship Demo Cases
* **Swimwear (`2020-07-20`, Rev `-25.66%`):** Rules out price compression (`ASP +10.62%`); keeps **Prior-Week Promo Pull-Forward** (`Lag-1 ASP -8.91%`), **Price Snap-Back Resistance**, and **Online Channel Contraction** (`-3.85 pts`).
* **Garment Full body (`2020-08-17`, Rev `-28.60%`):** Rules out promo pull-forward and channel shift; keeps **Price Hike Resistance** (`+5.52%` WoW) and **Hero SKU Exhaustion** (`-55.8%` on top-10 SKUs).

## Run Locally (30 Seconds)
    git clone https://github.com/<YOUR_GITHUB_USERNAME>/retail-causal-brain.git
    cd retail-causal-brain
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    streamlit run app.py

*(To rebuild `l2_weekly_facts.parquet` from raw Kaggle data, place `hm_90d_slice.parquet` in `data/` and run `python src/build_l2.py`.)*
