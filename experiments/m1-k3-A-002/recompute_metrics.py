#!/usr/bin/env python3
"""Regenerate the verifiable parts of metrics_evaluator.json from trace.jsonl.

- TSR = task-macro mean of per-task success (success = reward == 1 on a scored trial)
- pass^3 = share of tasks with all 3 trials successful
- DB / NL counts from reward_breakdown
- latency percentiles with numpy 'nearest' (frozen convention; linear is printed as a cross-check)
Run: .venv/bin/python experiments/m1-k3-A-002/recompute_metrics.py
"""
import collections, json, sys
from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parents[2]
trace = root / "experiments/m1-k3-A-002/trace.jsonl"
recs = [json.loads(l) for l in trace.open()]
rw = [r for r in recs if r.get("record_kind") == "reward" and r.get("evaluated")]
per = collections.defaultdict(list)
for r in rw:
    per[str(r["task_id"])].append(float(r["reward"]))
tsr = sum(sum(v) / len(v) for v in per.values()) / len(per)
pass3 = sum(1 for v in per.values() if len(v) == 3 and all(x == 1 for x in v)) / len(per)
ds = np.array(sorted(r["duration_seconds"] for r in rw))
out = {
    "n_tasks": len(per), "n_scored": len(rw), "tsr": tsr, "pass_hat_3": pass3,
    "db_pass": sum(1 for r in rw if r["reward_breakdown"]["DB"] == 1),
    "nl_assertion_pass": sum(1 for r in rw if r["reward_breakdown"].get("NL_ASSERTION") == 1),
    "latency_s_order_stat": {q: float(np.percentile(ds, q, method="lower")) for q in (50, 90, 95)},
    "latency_s_linear": {q: float(np.percentile(ds, q, method="linear")) for q in (50, 90, 95)},
    "latency_note": "冻结口径=次序统计量 lower（floor 索引，不插值），与 metrics_evaluator.json 一致；linear 仅作对照。",
}
frozen = json.load(open(root / "experiments/m1-k3-A-002/metrics_evaluator.json"))
checks = {
    "tsr": abs(out["tsr"] - frozen["tsr"]) < 1e-12,
    "pass_hat_3": abs(out["pass_hat_3"] - frozen["pass_hat_3"]) < 1e-12,
    "p50": round(out["latency_s_order_stat"][50],3) == frozen["latency_s"]["p50"],
    "p90": round(out["latency_s_order_stat"][90],3) == frozen["latency_s"]["p90"],
    "p95": round(out["latency_s_order_stat"][95],3) == frozen["latency_s"]["p95"],
}
out["checks_vs_metrics_json"] = checks
print(json.dumps(out, indent=1, ensure_ascii=False))
if not all(checks.values()):
    sys.exit(1)
