import duckdb
import yaml
import pandas as pd

OPS = {
    "<": lambda val, thr: val < thr,
    ">": lambda val, thr: val > thr,
}

def load_edges(path="config/l3_causal_edges.yaml"):
    with open(path, "r") as f:
        return yaml.safe_load(f)["edges"]

def get_l2_record(category: str, week_start: str, l2_path="data/l2_weekly_facts.parquet"):
    df = duckdb.query(f"""
        SELECT * FROM read_parquet('{l2_path}')
        WHERE product_group_name = '{category}' AND week_start = '{week_start}'
    """).df()
    if df.empty:
        raise ValueError(f"No L2 record found for {category} on {week_start}")
    return df.iloc[0].to_dict()

def evaluate_edge(edge, record):
    conds = edge.get("conditions") or [{
        "metric": edge["metric"],
        "op": edge["op"],
        "threshold": edge["threshold"],
    }]

    metrics, actuals, rules, results = [], [], [], []
    for c in conds:
        val = record.get(c["metric"])
        metrics.append(c["metric"])
        rules.append(f"{c['op']} {c['threshold']}")
        if pd.isna(val):
            actuals.append("N/A")
            results.append(None)
        else:
            actuals.append(f"{val:.2f}")
            results.append(OPS[c["op"]](val, c["threshold"]))

    if any(r is None for r in results):
        status = "INSUFFICIENT_DATA"
    elif all(results):
        status = "KEPT"
    else:
        status = "RULED_OUT"

    return {
        "effect": edge["effect"],
        "cause": edge["cause"],
        "lag_weeks": edge["lag_weeks"],
        "metric": " & ".join(metrics),
        "actual_value": " & ".join(actuals),
        "rule": " & ".join(rules),
        "status": status,
        "rationale": edge["rationale"],
    }

def walk_backwards(category: str, week_start: str, start_node="Category Revenue Drop"):
    edges = load_edges()
    record = get_l2_record(category, week_start)

    trace = []
    queue = [start_node]
    visited = set()

    while queue:
        current_effect = queue.pop(0)
        if current_effect in visited:
            continue
        visited.add(current_effect)

        candidate_edges = [e for e in edges if e["effect"] == current_effect]
        for edge in candidate_edges:
            step = evaluate_edge(edge, record)
            trace.append(step)
            if step["status"] == "KEPT":
                queue.append(edge["cause"])

    return record, trace

if __name__ == "__main__":
    for cat, wk in [("Swimwear", "2020-07-20"), ("Garment Full body", "2020-08-17")]:
        rec, trace = walk_backwards(cat, wk)
        print(f"\n=== {cat} | Week {wk} (Rev: {rec['rev_wow_pct']}% | Blended ASP: {rec['asp_wow_pct']}% | Price Index: {rec['price_index_wow_pct']}%) ===")
        for step in trace:
            icon = "✓" if step["status"] == "KEPT" else "✗"
            print(f"  [{icon} {step['status']}] {step['cause']} -> {step['effect']} "
                  f"| {step['metric']}={step['actual_value']} (rule: {step['rule']}, lag={step['lag_weeks']}w)")
