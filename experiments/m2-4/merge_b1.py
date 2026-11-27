#!/usr/bin/env python
"""B1 主 run（149 格）+ task112 补充 run（3 格）→ 合并 trace。

合并口径（Chief m00588 批准 A 方案、Reviewer 附加三条）：
1. task112 的三个 trial 全部来自 supplement run（主 run 的 task112 记录整段丢弃）；
2. 只保留一条 run_meta（主 run）与一条 run_end（按 150 格重算）；
3. run_meta.trace_sha256 重算、frozen.finish 同步更新，再跑 validate_trace。

supplement 0 次 judge 调用 → judge 成本记 0 并入主 run 的 judge 成本（不是未知）。
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from retail_lab.trace import compute_trace_sha256  # noqa: E402


def seal_trace(records: list[dict]) -> list[dict]:
    """与 scripts/run_trace.py:1072 同义：回填 run_meta.trace_sha256（hash 剔除自身）。"""
    records[0]["trace_sha256"] = compute_trace_sha256(records)
    return records

ROOT = Path(__file__).resolve().parents[2]
MAIN = ROOT / "experiments/m2-4-b1"
SUP = ROOT / "experiments/m2-4-b1-task112"
OUT = ROOT / "experiments/m2-4-b1-merged"
TASK_IDS_SUP = "112"


def load(directory: Path) -> list[dict]:
    with (directory / "trace.jsonl").open() as handle:
        return [json.loads(line) for line in handle if line.strip()]


def main() -> int:
    main_records = load(MAIN)
    sup_records = load(SUP)
    merged_run_id = main_records[0]["run_id"]

    dropped = [r for r in main_records[1:-1] if str(r.get("task_id")) == TASK_IDS_SUP]
    middle = [r for r in main_records[1:-1] if str(r.get("task_id")) != TASK_IDS_SUP]

    sup_middle = sup_records[1:-1]
    for record in sup_middle:
        record["run_id"] = merged_run_id

    merged = [main_records[0], *middle, *sup_middle]

    rewards = [r for r in merged if r["record_kind"] == "reward"]
    errors = [r for r in merged if r["record_kind"] == "error"]
    infra = [r for r in errors if r.get("kind") == "infrastructure_error"]
    judge_errors = [r for r in errors if r.get("kind") == "judge_error"]
    judge_calls = [r for r in merged if r["record_kind"] == "judge_call"]

    # 汇总必须**从记录重算**，不能把两个 run_end 相加——主 run 的 run_end 里
    # 仍含 task112 trial0/1 的成本与 token，而这两格已被丢弃（复核 43 MAJOR）。
    # 口径与 scripts/run_trace.py:1984 _accumulate 一致。
    def aggregate_message(records: list[dict]) -> tuple[dict, dict, dict]:
        costs = {role: None for role in ("agent", "user_simulator", "judge")}
        tokens = {role: None for role in ("agent", "user_simulator", "judge")}
        for role, actor in (("agent", "agent"), ("user_simulator", "user_simulator")):
            usage = [r["usage"] for r in records if r.get("record_kind") == "message" and r.get("actor") == actor and r.get("usage")]
            if usage:
                agg = tokens[role] or {"input_tokens": 0, "output_tokens": 0, "cached_input_tokens": 0, "cache_write_input_tokens": 0}
                for item in usage:
                    for key in ("input_tokens", "output_tokens", "cached_input_tokens", "cache_write_input_tokens"):
                        if item.get(key) is not None:
                            agg[key] = (agg[key] or 0) + item[key]
                tokens[role] = agg
            values = [r["cost_usd"] for r in records if r.get("record_kind") == "message" and r.get("actor") == actor and r.get("cost_usd") is not None]
            costs[role] = sum(values) if values else None
        calls = [r for r in records if r.get("record_kind") == "judge_call"]
        if calls:
            agg = tokens["judge"] or {"input_tokens": 0, "output_tokens": 0, "cached_input_tokens": 0, "cache_write_input_tokens": 0}
            for call in calls:
                for key in ("input_tokens", "output_tokens", "cached_input_tokens", "cache_write_input_tokens"):
                    if call.get(key) is not None:
                        agg[key] = (agg[key] or 0) + call[key]
            tokens["judge"] = agg
            values = [c["cost_usd"] for c in calls if c.get("cost_usd") is not None]
            costs["judge"] = sum(values) if values else None
        return costs, tokens, {"n_judge_calls": len(calls), "n_judge_retries": sum(1 for c in calls if c.get("judge_retry"))}

    cost_by_role, tokens_by_role, judge_stats = aggregate_message(merged)

    main_end, sup_end = main_records[-1], sup_records[-1]
    run_end = json.loads(json.dumps(main_end))
    run_end.update(
        {
            "finished_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "n_simulations": len(rewards) + len(infra) + len(judge_errors),
            "n_scored": len(rewards),
            "n_not_evaluated": sum(1 for r in rewards if not r["evaluated"]) + len(judge_errors),
            "n_infra_error": len(infra),
            "n_errors": len(errors),
            "n_judge_errors": len(judge_errors),
            "n_judge_retries": judge_stats["n_judge_retries"],
            "n_judge_calls": judge_stats["n_judge_calls"],
            "aborted": False,
            "abort_reason": None,
            "tokens_by_role": tokens_by_role,
            "cost_by_role_usd": cost_by_role,
            "cost_total_usd": (
                sum(cost_by_role.values()) if all(v is not None for v in cost_by_role.values()) else None
            ),
        }
    )
    merged.append(run_end)
    sealed = seal_trace(merged)

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "trace.jsonl").open("w") as handle:
        for record in sealed:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    frozen = json.loads((MAIN / "frozen.json").read_text())
    frozen["finish"] = {
        **(frozen.get("finish") or {}),
        "finished_at": run_end["finished_at"],
        "n_records": len(sealed),
        "n_scored": run_end["n_scored"],
        "n_not_evaluated": run_end["n_not_evaluated"],
        "n_infra_error": run_end["n_infra_error"],
        "n_errors": run_end["n_errors"],
        "n_judge_errors": run_end["n_judge_errors"],
        "n_judge_retries": run_end["n_judge_retries"],
        "aborted": False,
        "trace_sha256": sealed[0]["trace_sha256"],
        "verdicts_sha256": None,
    }
    (OUT / "frozen.json").write_text(json.dumps(frozen, ensure_ascii=False, indent=2) + "\n")

    print(f"merged records={len(sealed)} dropped_from_main={len(dropped)} added_from_supp={len(sup_middle)}")
    print(f"n_scored={run_end['n_scored']} n_infra={run_end['n_infra_error']} n_judge_errors={run_end['n_judge_errors']}")
    print(f"cost_total_usd={run_end['cost_total_usd']:.10f} by_role={cost_by_role}")
    print(f"trace_sha256={sealed[0]['trace_sha256']}")
    print(f"sup_trace_sha256={sup_records[0]['trace_sha256']}")
    print(f"main_trace_sha256={main_records[0]['trace_sha256']}")
    print(f"main_run_id={merged_run_id} sup_run_id={sup_records[0]['run_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
