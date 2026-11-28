#!/usr/bin/env python
"""M2-6 拆模块（LOO）分析：只读 trace，产出点估计与配对差。

用法：
    .venv/bin/python experiments/m2-6/analyze_loo.py            # 写 summary.json
    .venv/bin/python experiments/m2-6/analyze_loo.py --print    # 只打印

口径：
- 两组各 30 格（Dev30 × 1 trial），不是 150 格；只作探索性归因，不写因果。
- 对照是 B4 在**同一 30 个 Dev task** 上的 rollout（experiments/m2-5-b4-rollout，46 条取 Dev30 子集）。
- 配对差 = 逐任务 reward 差；区间用配对 Bootstrap（10,000 次、单一 Random(20261124)、percentile 第 250/9750）。
- 只统计 record_kind == "reward" 的记录；cost 取自 run_end。
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEV = json.loads((ROOT / "data/splits/retail50/dev.json").read_text())["task_ids"]
DEV = {str(t) for t in DEV}

ARMS = {
    "B4": None,  # 仅取基线，本身不参与"差"
    "B4_minus_dynamic_context": "experiments/m2-6-loo-dc/trace.jsonl",
    "B4_minus_skills": "experiments/m2-6-loo-sk/trace.jsonl",
}
B4_TRACE = "experiments/m2-5-b4-rollout/trace.jsonl"

SEED = 20261124
N_BOOT, LO, HI = 10000, 250, 9750


def load_rewards(rel: str) -> dict[str, float]:
    out = {}
    for line in (ROOT / rel).open(encoding="utf-8"):
        rec = json.loads(line)
        if rec.get("record_kind") == "reward" and str(rec["task_id"]) in DEV:
            out[str(rec["task_id"])] = rec["reward"]
    return out


def load_run_end(rel: str) -> dict:
    end = {}
    for line in (ROOT / rel).open(encoding="utf-8"):
        rec = json.loads(line)
        if rec.get("record_kind") == "run_end":
            end = {
                "run_id": rec.get("run_id"),
                "n_scored": rec.get("n_scored"),
                "n_infra_error": rec.get("n_infra_error"),
                "n_errors": rec.get("n_errors"),
                "n_judge_errors": rec.get("n_judge_errors"),
                "n_judge_retries": rec.get("n_judge_retries"),
                "n_judge_calls": rec.get("n_judge_calls"),
                "cost_total_usd": rec.get("cost_total_usd"),
                "cost_by_role_usd": rec.get("cost_by_role_usd"),
                "trace_sha256": rec.get("trace_sha256"),
            }
    return end


def paired(rng, arm: dict[str, float], base: dict[str, float]) -> dict:
    keys = sorted(set(arm) & set(base))
    diffs = [arm[k] - base[k] for k in keys]
    obs = statistics.mean(diffs) if diffs else 0.0
    samples = sorted(statistics.mean(rng.choice(diffs) for _ in diffs) for _ in range(N_BOOT)) if diffs else [0.0]
    return {
        "n_pairs": len(keys),
        "mean_arm": round(statistics.mean(arm[k] for k in keys), 4) if keys else None,
        "mean_base": round(statistics.mean(base[k] for k in keys), 4) if keys else None,
        "delta": round(obs, 4),
        "ci95": [round(samples[LO], 4), round(samples[HI], 4)],
        "better": sum(1 for d in diffs if d > 0),
        "worse": sum(1 for d in diffs if d < 0),
        "same": sum(1 for d in diffs if d == 0),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--print", action="store_true", dest="do_print")
    ap.add_argument("--out", default="experiments/m2-6/loo_summary.json")
    args = ap.parse_args()

    base = load_rewards(B4_TRACE)
    rng = random.Random(SEED)
    result = {
        "split": "data/splits/retail50/dev.json",
        "n_tasks": len(DEV),
        "n_trials": 1,
        "baseline": {"exp_id": "m2-5-b4-rollout", "n": len(base), "mean_reward": round(statistics.mean(base.values()), 4)},
        "arms": {},
    }
    for name in ("B4_minus_dynamic_context", "B4_minus_skills"):
        rel = ARMS[name]
        arm = load_rewards(rel) if rel else {}
        result["arms"][name] = {
            "trace": rel,
            "n": len(arm),
            "mean_reward": round(statistics.mean(arm.values()), 4) if arm else None,
            "paired_vs_B4": paired(rng, arm, base),
            "run_end": load_run_end(rel) if rel else None,
        }

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.do_print:
        print(text)
    else:
        out = ROOT / args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
