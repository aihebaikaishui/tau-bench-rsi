"""M2-5 九维诊断：对 B1–B4 在 Dev30+Regression16（devreg46）上的 rollout trace 打分。

口径（docs/EXPERIMENTS.md §19.3 / experiments/m2-5/nine_dim_184_protocol.json）：
- judge `anthropic/global.moonshotai.kimi-k3.1`、effort none、max_tokens 3072、无 temperature；
- prompt 版本 `m2-nine-dim-v1`，跑前冻结，逐 call 落 `prompt_sha256 = sha256(canonical_json({system,user}))`；
- 只读 devreg46（Dev30+Reg16），Test/Holdout 直连断言拦截；
- 每个 arm 46 条、每格至多 1 次 JSON 重试（重试单独计数并计入 cap）；
- D7 未书面确认前一律 N/A，不进分母。

复用 experiments/m1-8/nine_dim.py 的 prompt/precheck/derive 逻辑，只改输入 trace、max_tokens 与运行记账。
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "experiments/m1-8/nine_dim.py"
spec = importlib.util.spec_from_file_location("nine_dim_m1", BASE)
m1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m1)

JUDGE_MAX_TOKENS = 3072
PROMPT_VERSION = "m2-nine-dim-v1"
ARMS = {"B1": ["experiments/m2-5-b1-rollout"], "B2": ["experiments/m2-5-b2-rollout"],
        "B3": ["experiments/m2-5-b3-rollout"], "B4": ["experiments/m2-5-b4-rollout"],
        # A 复用 M1-8 的 46 条 Dev/Reg trace（cal-pilot 5 + rollout-dev2 25 + rollout-reg 16）
        "A": ["experiments/m1-8-cal-pilot", "experiments/m1-8-rollout-dev2", "experiments/m1-8-rollout-reg"],
        # M3-6（Chief 2026-11-29 GO）：C 组 devreg46 46×1 rollout，DSH runtime，trace 为轻量
        # schema（message+reward；无 run_meta/run_end/db_snapshot，M3-7 注明口径差异）。
        "C": ["experiments/m3-6"]}


def devreg_ids():
    p = ROOT / "data/splits/retail50/devreg46.json"
    payload = json.loads(p.read_text())
    assert payload["status"] == "FROZEN"
    return [str(t) for t in payload["task_ids"]]


def patch_globals():
    # 模块级常量决定 call_model 的 max_tokens
    m1.JUDGE_MAX_TOKENS = JUDGE_MAX_TOKENS
    m1.PROMPT_VERSION = PROMPT_VERSION
    m1.hashlib = hashlib  # m1-8 模块只在 main() 内 import hashlib


def rewrite_precheck_d7(pre):
    pre["D7"] = {"verdict": "N/A", "reason": "no written confirmation of online verifier for this arm"}
    return pre


def build_plan(arm, trace_paths):
    tasks = m1.tasks_by_id()
    allowed = set(devreg_ids())
    by_task = {}
    for trace_path in trace_paths:
        for r in m1.load_jsonl(trace_path):
            if r.get("task_id") is None:
                continue
            by_task.setdefault(str(r["task_id"]), []).append(r)
    plan = []
    for tid in sorted(by_task, key=int):
        if tid not in allowed:
            raise SystemExit(f"task {tid} 不在 devreg46（Test/Holdout 禁入）")
        recs = by_task[tid]
        reward = [r for r in recs if r.get("record_kind") == "reward"]
        if not reward:
            raise SystemExit(f"task {tid} 无 reward 记录，trace 不完整")
        task = tasks[tid]
        conv, refs = m1.transcript(recs)
        pre = rewrite_precheck_d7(m1.prechecks(recs, task))
        system, user = m1.judge_prompt(task, conv, f"b{tid}")
        plan.append({"task_id": tid, "arm": arm, "case_type": m1.classify(task),
                     "native_reward": reward[0]["reward"], "system": system, "user": user,
                     "refs": refs, "prechecks": pre,
                     "est_input_tokens": (len(system) + len(user) + 3) // 4})
    assert len(plan) == 46, f"{arm} plan={len(plan)} 条，应为 46"
    return plan


def execute(a):
    import os
    assert os.environ.get("KARE_GATEWAY_KEY"), "KARE_GATEWAY_KEY missing"
    plan = build_plan(a.arm, [ROOT / d / "trace.jsonl" for d in ARMS[a.arm]])
    out_path = Path(a.out)
    results, spent = [], 0.0
    if a.resume and out_path.exists():
        prev = json.loads(out_path.read_text())
        results = prev.get("results") or []
        spent = float((prev.get("summary") or {}).get("cost_usd") or 0)
    done = {r["task_id"] for r in results}
    errors, retries = [], 0
    for i, p in enumerate(plan, 1):
        if p["task_id"] in done:
            continue
        if spent + 0.16 > a.cap_usd:
            sys.stderr.write(f"STOP cap guard {spent:.4f} + est 0.16 > {a.cap_usd}\n")
            break
        attempts, user_msg = [], p["user"]
        for attempt in (1, 2):
            t0 = time.time()
            try:
                resp = m1.call_model(p["system"], user_msg)
                content = m1.strip_fence(resp.choices[0].message.content)
                raw = resp.usage
                usage = dict(raw) if isinstance(raw, dict) else (getattr(raw, "__dict__", {}) or {})
                c = m1.cost_of(usage)
                spent += c
                try:
                    out = json.loads(content)
                    m1.validate_out(out, p["refs"])
                except Exception as e:
                    attempts.append({"attempt": attempt, "json_valid": False, "cost_usd": round(c, 7),
                                     "usage": usage, "error": f"{type(e).__name__}: {e}"})
                    user_msg = p["user"] + ("\n\nYour previous reply failed validation (invalid JSON or unknown evidence id). "
                                            "Return strict JSON only, cite only mN ids present above.")
                    if attempt == 1:
                        retries += 1
                    continue
                attempts.append({"attempt": attempt, "json_valid": True, "cost_usd": round(c, 7), "usage": usage,
                                 "latency_s": round(time.time() - t0, 3)})
                break
            except Exception as e:
                attempts.append({"attempt": attempt, "json_valid": False, "error": f"{type(e).__name__}: {e}",
                                 "latency_s": round(time.time() - t0, 3)})
                if attempt == 1:
                    retries += 1
        if not attempts or not attempts[-1].get("json_valid"):
            errors.append({"task_id": p["task_id"], "attempts": attempts})
            print(f"[{i}/46] {a.arm} task {p['task_id']} ERROR", flush=True)
        else:
            out = m1.apply_precheck(json.loads(m1.strip_fence(content)), p["prechecks"])
            results.append({"task_id": p["task_id"], "arm": a.arm, "case_type": p["case_type"],
                            "native_reward": p["native_reward"], "dimensions": out["dimensions"],
                            "gate_flags": out.get("gate_flags", []), "judge_case_class": out.get("case_class"),
                            "case_class": m1.derive_case(out), "one_line": out.get("one_line"),
                            "prechecks": p["prechecks"], "attempts": attempts,
                            "cost_usd": round(sum(x.get("cost_usd") or 0 for x in attempts), 7),
                            "prompt_version": PROMPT_VERSION, "max_tokens": JUDGE_MAX_TOKENS,
                            "prompt_sha256": m1.prompt_sha256(p["system"], p["user"]),
                            "prompt_sha256_scope": "sha256(canonical_json({system,user}))"})
            print(f"[{i}/46] {a.arm} task {p['task_id']} {results[-1]['case_class']} "
                  f"native={p['native_reward']} ${spent:.4f}", flush=True)
        if spent > a.cap_usd:
            sys.stderr.write(f"FATAL cap exceeded {spent:.4f} > {a.cap_usd}\n")
            break
        out_path.write_text(json.dumps({"summary": {"mode": "partial", "arm": a.arm, "n_done": len(results),
                                                    "n_errors": len(errors), "retries": retries,
                                                    "cost_usd": round(spent, 7), "cap_usd": a.cap_usd,
                                                    "prompt_version": PROMPT_VERSION,
                                                    "judge_max_tokens": JUDGE_MAX_TOKENS,
                                                    "run_id": a.run_id},
                                        "results": results}, indent=2, ensure_ascii=False))
    classes = ["Good", "Improvable", "Bad", "Uncertain"]
    summary = {"mode": "execute", "arm": a.arm, "run_id": a.run_id, "n_planned": 46, "n_done": len(results),
               "n_errors": len(errors), "retries": retries,
               "classes": {c: sum(1 for r in results if r["case_class"] == c) for c in classes},
               "cost_usd": round(spent, 7), "cap_usd": a.cap_usd,
               "judge": {"model": m1.JUDGE_MODEL, "max_tokens": JUDGE_MAX_TOKENS, "reasoning_effort": "none",
                         "temperature": None, "pricing_version": "2026-11-26.4"},
               "prompt_version": PROMPT_VERSION,
               "prompt_sha256_unique": len({r["prompt_sha256"] for r in results}),
               "errors": errors, "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    out_path.write_text(json.dumps({"summary": summary, "results": results}, indent=2, ensure_ascii=False))
    print(json.dumps({k: summary[k] for k in ("arm", "n_done", "n_errors", "retries", "classes", "cost_usd")}, indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=list(ARMS), required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--cap-usd", type=float, required=True)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    patch_globals()
    if a.dry_run:
        plan = build_plan(a.arm, [ROOT / d / "trace.jsonl" for d in ARMS[a.arm]])
        tin = sum(p["est_input_tokens"] for p in plan)
        est = tin / 1e6 * 4.0 + 46 * 900 / 1e6 * 20.0
        print(json.dumps({"arm": a.arm, "n": len(plan), "est_input_tokens": tin,
                          "est_cost_usd": round(est, 4),
                          "case_types": {k: sum(1 for p in plan if p["case_type"] == k) for k in ("action", "mixed", "info")},
                          "native_mean": round(sum(p["native_reward"] for p in plan) / len(plan), 4),
                          "tasks": [p["task_id"] for p in plan]}, indent=1))
        return 0
    if a.execute:
        return execute(a)
    ap.error("need --dry-run or --execute")
    return 2


if __name__ == "__main__":
    sys.exit(main())
