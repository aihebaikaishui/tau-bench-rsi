#!/usr/bin/env python3
"""M1-9：Judge 配对复评（GLM-5+low → K3.1+none）。

只重跑 M1-A-001 的 NL_ASSERTION judge 调用（48 calls / 81 assertions），
不重跑 agent/DB，不改 M1-2 的 reward/TSR。输入来自冻结 Test50，仅作
Judge 组合敏感性，不产生新的 Test 九维结论。

用法：
  python experiments/m1-9/judge_recheck.py --dry-run
  KARE_GATEWAY_KEY=... PYTHONPATH=src:upstream/tau2-bench/src \
    python experiments/m1-9/judge_recheck.py --execute --cap-usd 1.5
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "experiments" / "m1-3"))

import replay_tiers as rt  # noqa: E402

TRACE = REPO / "experiments" / "m1-A-001" / "trace.jsonl"
FROZEN = REPO / "experiments" / "m1-A-001" / "frozen.json"
OUT_DIR = REPO / "experiments" / "m1-9"
PRICING = REPO / "configs" / "pricing.yaml"
JUDGE_MODEL = "anthropic/global.moonshotai.kimi-k3.1"
JUDGE_ARGS = {
    "api_base": "http://127.0.0.1:8787",
    "reasoning_effort": "none",
    "max_tokens": 1024,
}
PRICING_MODEL = "global.moonshotai.kimi-k3.1"
CAP_DEFAULT = 1.5


def wilson(k: int, n: int, z: float = 1.959963984540054) -> list[float] | None:
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(centre - half, 6), round(centre + half, 6)]


def mcnemar_exact(b: int, c: int) -> float | None:
    n = b + c
    if n == 0:
        return None
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / (2**n)
    return round(min(1.0, 2 * tail), 8)


def cost_of(pricing: dict, call: dict) -> float | None:
    model = pricing["models"][PRICING_MODEL]
    inp = call.get("prompt_tokens")
    out = call.get("completion_tokens")
    if inp is None or out is None:
        return None
    cached = call.get("cached_tokens") or 0
    write = call.get("cache_write_tokens") or 0
    uncached = max(0, int(inp) - int(cached) - int(write))
    return (
        uncached / 1e6 * float(model["input_per_1m"])
        + int(cached) / 1e6 * float(model["cache_read_per_1m"])
        + int(write) / 1e6 * float(model["cache_write_per_1m"])
        + int(out) / 1e6 * float(model["output_per_1m"])
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--cap-usd", type=float, default=CAP_DEFAULT)
    args = ap.parse_args()

    import yaml

    from retail_lab.judge import apply_judge_override, judge_calls
    from tau2.domains.retail.environment import get_tasks
    from tau2.evaluator.evaluator_nl_assertions import NLAssertionsEvaluator

    records = rt.load_records(TRACE)
    grouped = rt.group(records)
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    trace_sha = rt.compute_trace_sha256(records)
    expected = ((frozen.get("finish") or {}).get("trace_sha256"))
    if expected and trace_sha != expected:
        print(f"FATAL trace sha mismatch {trace_sha} != {expected}", file=sys.stderr)
        return 2

    messages: dict = defaultdict(list)
    for rec in grouped["message"]:
        messages[rt.msg_key(rec)].append(rec)
    judge_calls_trace = {(str(r["task_id"]), int(r["trial"])): r for r in grouped["judge_call"]}
    tasks = {str(t.id): t for t in get_tasks(None)}
    baseline = {
        (str(r["task_id"]), int(r["trial"]), int(r["assertion_index"])): r
        for r in grouped["assertion_eval"]
    }

    plan = []
    for rec in grouped["reward"]:
        key = (str(rec["task_id"]), int(rec["trial"]))
        criteria = tasks[key[0]].evaluation_criteria
        assertions = (criteria.nl_assertions if criteria else None) or []
        if assertions and key in judge_calls_trace:
            plan.append((key, assertions))
    n_assertions = sum(len(a) for _, a in plan)
    print(f"plan: {len(plan)} calls / {n_assertions} assertions; trace_sha={trace_sha}")

    pricing_text = PRICING.read_text(encoding="utf-8")
    pricing = yaml.safe_load(pricing_text)

    precheck = {
        "mode": "execute" if args.execute else "dry_run",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "trace_sha256": trace_sha,
        "frozen_trace_sha256": expected,
        "n_calls": len(plan),
        "n_assertions": n_assertions,
        "judge_model": JUDGE_MODEL,
        "judge_args": JUDGE_ARGS,
        "pricing_model": PRICING_MODEL,
        "pricing_version": pricing.get("version"),
        "cap_usd": args.cap_usd,
        "estimated_cost_usd": round(225590/1e6*4.0 + 7868/1e6*20.0, 7),
        "scope": "Judge 组合敏感性（GLM-5+low → K3.1+none）；不改 M1-2 reward/TSR/pass^3",
    }
    if not args.execute:
        print(json.dumps(precheck, ensure_ascii=False, indent=1))
        print("dry-run: 未调用模型。")
        return 0
    if (len(plan), n_assertions) != (48, 81):
        print(f"FATAL expected 48/81 got {len(plan)}/{n_assertions}", file=sys.stderr)
        return 2

    override = apply_judge_override(
        model=JUDGE_MODEL, args=JUDGE_ARGS, base_url=JUDGE_ARGS["api_base"], revision="unknown"
    )

    calls, flips, errors = [], [], []
    cost_total = 0.0
    aborted = False
    for key, assertions in plan:
        before = len(judge_calls())
        try:
            checks = NLAssertionsEvaluator.evaluate_nl_assertions(
                rt._to_messages(messages[key]), assertions
            )
            new_calls = judge_calls()[before:]
            if len(new_calls) != 1:
                raise RuntimeError(f"expected 1 judge call, got {len(new_calls)}")
            call = new_calls[0]
            cost = cost_of(pricing, call)
            if cost is None:
                raise RuntimeError("judge usage missing; refuse to continue")
            cost_total += cost
            gateway = call.get("gateway") or {}
            by_text = {c.nl_assertion: c for c in checks}
            per = []
            for idx, text in enumerate(assertions):
                check = by_text.get(text)
                if check is None:
                    raise RuntimeError(f"assertion {idx} missing")
                old = baseline.get((key[0], key[1], idx))
                old_met = None if old is None else bool(old.get("met"))
                new_met = bool(check.met)
                per.append(
                    {
                        "assertion_index": idx,
                        "assertion_text": text,
                        "old_met": old_met,
                        "new_met": new_met,
                        "new_justification": check.justification,
                    }
                )
                if old_met is not None and old_met != new_met:
                    flips.append(
                        {
                            "task_id": key[0],
                            "trial": key[1],
                            "assertion_index": idx,
                            "assertion_text": text,
                            "direction": "false_to_true" if new_met else "true_to_false",
                            "old_justification": old.get("justification"),
                            "new_justification": check.justification,
                        }
                    )
            calls.append(
                {
                    "task_id": key[0],
                    "trial": key[1],
                    "n_assertions": len(assertions),
                    "requested_model": call.get("requested_model"),
                    "response_model": call.get("response_model"),
                    "reasoning_effort": call.get("reasoning_effort"),
                    "max_tokens": call.get("max_tokens"),
                    "prompt_tokens": call.get("prompt_tokens"),
                    "completion_tokens": call.get("completion_tokens"),
                    "cached_tokens": call.get("cached_tokens"),
                    "cache_write_tokens": call.get("cache_write_tokens"),
                    "gateway": gateway,
                    "prompt_sha256": call.get("prompt_sha256"),
                    "trace_prompt_sha256": judge_calls_trace[key].get("prompt_sha256"),
                    "cost_usd": round(cost, 10),
                    "assertions": per,
                }
            )
            if cost_total > args.cap_usd:
                aborted = True
                errors.append({"error": "budget_cap_exceeded", "cost_total": cost_total})
                break
        except Exception as exc:  # noqa: BLE001
            errors.append(
                {"task_id": key[0], "trial": key[1], "error": type(exc).__name__, "message": str(exc)}
            )
            break

    n = len(flips)
    total_assertions = sum(c["n_assertions"] for c in calls)
    flips_by_dir = Counter(f["direction"] for f in flips)
    result = {
        "tier": "M1-9",
        "mode": "execute",
        "executed": not aborted and not errors,
        "aborted": aborted,
        "judge": {
            "model": JUDGE_MODEL,
            "args": JUDGE_ARGS,
            "provider": override.get("provider"),
            "revision": override.get("revision"),
            "is_upstream_default": override.get("is_upstream_default"),
            "upstream_original": override.get("upstream_original"),
            "api_key_source": override.get("api_key_source"),
            "code_commit": override.get("code_commit"),
        },
        "pricing": {
            "version": pricing.get("version"),
            "model": PRICING_MODEL,
            "file_sha256": rt.sha256_text(pricing_text),
        },
        "run_scope": {
            "source_trace": "experiments/m1-A-001/trace.jsonl",
            "trace_sha256": trace_sha,
            "label": "模型+effort 组合敏感性，非模型消融，不宣称等价",
            "test_use": "冻结 Test50 输入仅用于 Judge 敏感性复评，不用于九维标定/调参",
        },
        "cap_usd": args.cap_usd,
        "cost_usd": round(cost_total, 10),
        "cost_cny": round(cost_total * 7.25, 4),
        "cap_ok": cost_total <= args.cap_usd,
        "n_calls": len(calls),
        "n_assertions_expected": n_assertions,
        "n_assertions": total_assertions,
        "n_errors": len(errors),
        "errors": errors,
        "prompt_sha_match": sum(1 for c in calls if c["prompt_sha256"] == c["trace_prompt_sha256"]),
        "flip_count": n,
        "flip_rate": round(n / max(1, total_assertions), 6),
        "flip_rate_wilson_95": wilson(n, total_assertions),
        "flips_by_direction": dict(flips_by_dir),
        "mcnemar_exact_p": mcnemar_exact(
            flips_by_dir.get("true_to_false", 0), flips_by_dir.get("false_to_true", 0)
        ),
        "flips": flips,
        "calls": calls,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "recheck.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT_DIR / "judge_evidence.json").write_text(
        json.dumps(
            {
                "purpose": "M1-9 judge recheck metadata (GLM-5+low -> K3.1+none)",
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "judge": result["judge"],
                "pricing": result["pricing"],
                "run_scope": result["run_scope"],
                "cap_usd": args.cap_usd,
                "note": "不修改 experiments/m1-A-001/frozen.json",
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {k: result[k] for k in ("executed", "n_calls", "n_assertions", "flip_count", "flip_rate", "flips_by_direction", "cost_usd", "cap_ok", "n_errors")},
            ensure_ascii=False,
        )
    )
    return 0 if result["executed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
