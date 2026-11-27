#!/usr/bin/env python3
"""M2-3 成本标定分析：从 trace 汇总逐任务 agent/user/judge 分账与分项外推。

只读 trace.jsonl，不重新评分、不改官方 reward。
用法：python experiments/m2-3/analyze.py experiments/m2-3-calib/trace.jsonl
输出：experiments/m2-3/calibration_result.json（stdout 同时打印摘要）
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


def usd(x: float | None) -> float | None:
    return None if x is None else round(x, 10)


def main() -> int:
    trace_path = Path(sys.argv[1] if len(sys.argv) > 1 else "experiments/m2-3-calib/trace.jsonl")
    out_path = trace_path.parent.parent / "calibration_result.json"

    records = [json.loads(line) for line in trace_path.open(encoding="utf-8")]
    kinds = Counter(r.get("record_kind") for r in records)

    cost = defaultdict(lambda: defaultdict(float))  # task -> role -> usd
    tokens = defaultdict(lambda: defaultdict(lambda: Counter()))
    calls = defaultdict(lambda: Counter())  # task -> actor/method count
    reward = {}
    db_hash = {}
    latency = defaultdict(list)

    for r in records:
        tid = r.get("task_id")
        if tid is None:
            continue
        rk = r.get("record_kind")
        if rk == "message":
            actor = r.get("actor")
            if actor in ("agent", "user_simulator") and r.get("cost_usd") is not None:
                cost[tid][actor] += r["cost_usd"]
            if actor in ("agent", "user_simulator"):
                calls[tid][actor] += 1
                usage = r.get("usage") or {}
                for k in ("input_tokens", "output_tokens", "cached_input_tokens", "cache_write_input_tokens"):
                    v = usage.get(k)
                    if isinstance(v, int):
                        tokens[tid][actor][k] += v
                if isinstance(r.get("generation_time_seconds"), (int, float)):
                    latency[tid].append(r["generation_time_seconds"])
        elif rk == "judge_call":
            cost[tid]["judge"] += r.get("cost_usd") or 0.0
            calls[tid]["judge"] += 1
            for k in ("input_tokens", "output_tokens", "cached_input_tokens", "cache_write_input_tokens"):
                v = r.get(k)
                if isinstance(v, int):
                    tokens[tid]["judge"][k] += v
            if isinstance(r.get("latency_ms"), (int, float)):
                latency[tid].append(r["latency_ms"] / 1000.0)
        elif rk == "reward":
            reward[tid] = r.get("reward")
        elif rk == "db_snapshot":
            db_hash[tid] = r.get("upstream_db_hash") or r.get("db_hash")

    run_meta = next((r for r in records if r.get("record_kind") == "run_meta"), {})
    run_end = next((r for r in records if r.get("record_kind") == "run_end"), {})

    tasks = []
    for tid in run_meta.get("task_ids", sorted(cost, key=lambda x: int(x))):
        c = cost[tid]
        total = sum(c.get(r, 0.0) for r in ("agent", "user_simulator", "judge"))
        t = {role: dict(tokens[tid][role]) for role in ("agent", "user_simulator", "judge")}
        tasks.append(
            {
                "task_id": tid,
                "reward": reward.get(tid),
                "db_hash": db_hash.get(tid),
                "cost_usd": {r: usd(c.get(r, 0.0)) for r in ("agent", "user_simulator", "judge")},
                "cost_total_usd": usd(total),
                "tokens": t,
                "calls": dict(calls[tid]),
                "turns": calls[tid].get("agent", 0),
            }
        )

    scored = [t for t in tasks if t["reward"] is not None]
    totals = [t["cost_total_usd"] for t in tasks if t["cost_total_usd"] is not None]
    max_task = max(tasks, key=lambda t: t["cost_total_usd"] or 0.0) if tasks else None
    min_task = min(tasks, key=lambda t: t["cost_total_usd"] or 0.0) if tasks else None
    mean = sum(totals) / len(totals) if totals else None

    # 分项外推：M2-4 600 条、M2-6 60 条按最坏单任务；M2-5 184 次按 judge 单 call。
    worst = max_task["cost_total_usd"] if max_task else None
    judge_calls = sum(calls[t].get("judge", 0) for t in calls)
    judge_cost = sum(cost[t].get("judge", 0.0) for t in cost)
    judge_unit = judge_cost / judge_calls if judge_calls else None
    task3 = next((t for t in tasks if t["task_id"] == "3"), None)

    result = {
        "exp_id": run_meta.get("exp_id"),
        "run_id": run_meta.get("run_id"),
        "trace": str(trace_path),
        "record_kinds": dict(kinds),
        "n_tasks": len(tasks),
        "n_scored": len(scored),
        "n_errors": run_end.get("n_errors"),
        "n_infra_error": run_end.get("n_infra_error"),
        "n_judge_errors": run_end.get("n_judge_errors"),
        "n_judge_retries": run_end.get("n_judge_retries"),
        "cost_total_usd": usd(run_end.get("cost_total_usd")),
        "cost_by_role_usd": {k: usd(v) for k, v in (run_end.get("cost_by_role_usd") or {}).items()},
        "pricing_version": run_end.get("price_table_version") or run_meta.get("pricing_version"),
        "tasks": tasks,
        "summary": {
            "min_task": {"task_id": min_task["task_id"], "cost_total_usd": min_task["cost_total_usd"]} if min_task else None,
            "max_task": {"task_id": max_task["task_id"], "cost_total_usd": max_task["cost_total_usd"]} if max_task else None,
            "mean_task_usd": usd(mean),
            "task3_usd": task3["cost_total_usd"] if task3 else None,
            "judge_calls": judge_calls,
            "judge_unit_usd": usd(judge_unit),
        },
        "projection": {
            "M2-4_600x_max": usd(600 * worst) if worst is not None else None,
            "M2-4_cap_usd": 58.4,
            "M2-5_184x_judge_unit": usd(184 * judge_unit) if judge_unit is not None else None,
            "M2-5_cap_usd": 8.6,
            "M2-6_60x_max": usd(60 * worst) if worst is not None else None,
            "M2-6_cap_usd": 6.0,
        },
    }
    out_path.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
