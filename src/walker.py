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
            val = record.get(edge["metric"])
            if pd.isna(val):
                status = "INSUFFICIENT_DATA"
            else:
                passed = OPS[edge["op"]](val, edge["threshold"])
                status = "KEPT" if passed else "RULED_OUT"

            trace.append({
                "effect": edge["effect"],
                "cause": edge["cause"],
                "lag_weeks": edge["lag_weeks"],
                "metric": edge["metric"],
                "actual_value": val,
                "rule": f"{edge['op']} {edge['threshold']}",
                "status": status,
                "rationale": edge["rationale"],
            })

            if status == "KEPT":
                queue.append(edge["cause"])

    return record, trace

if __name__ == "__main__":
    for cat, wk in [("Swimwear", "2020-07-20"), ("Garment Full body", "2020-08-17")]:
        rec, trace = walk_backwards(cat, wk)
        print(f"\n=== {cat} | Week {wk} (Rev WoW: {rec['rev_wow_pct']}%) ===")
        for step in trace:
            icon = "✓" if step["status"] == "KEPT" else "✗"
            print(f"  [{icon} {step['status']}] {step['cause']} -> {step['effect']} "
                  f"| {step['metric']}={step['actual_value']} (rule: {step['rule']}, lag={step['lag_weeks']}w)")
