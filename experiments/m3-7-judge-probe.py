#!/usr/bin/env python
"""M3-7 judge 稳定性探针：重放 B4 trace 的 48 个 nl_assertions judge 调用。

设计（experiments/m3-7-judge-probe-plan.json）：
- 材料：experiments/m2-4-b4/trace.jsonl 的 48 个 judge_call（task 16/19/21/36/38/39/
  40/47/59/63/68/70/89/104/105/107 × trial 0/1/2，每格 1 次调用）。
- 重放：从 message 记录重建轨迹 → evaluate_nl_assertions 的真实 prompt 模板
  → 用原 judge 配置（anthropic/zai.glm-5 / max_tokens 1024 / reasoning_effort low /
  api_base http://127.0.0.1:8787）重新采样；不重跑 Agent。
- 逐 call 复算 prompt_sha256 并与 trace 的 judge_call.prompt_sha256 比对，
  不等则该 call 记 replay_mismatch 并跳过（不入分母的记 abort）。
- flip 定义：新采样与原判（assertion_eval.met）在断言级不一致。
  judge 一次调用可评多条断言（81 条断言 / 48 calls）。
- 判据：断言级 flips ≤2（≈2.5pp）稳定；3–4 报告注明噪声；≥5 停并报。
- cap $1.4；单 call 失败重试 ≤1 并计入 cap；异常立即停。

零成本核验已过（2026-11-28）：48/48 prompt_sha256 复算相等
（见 probe_verify.json，stub replay 无模型调用）。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(REPO, "upstream", "tau2-bench", "src"))
sys.path.insert(0, os.path.join(REPO, "src"))

TRACE = os.path.join(REPO, "experiments", "m2-4-b4", "trace.jsonl")
TASKS = os.path.join(REPO, "upstream", "tau2-bench", "data", "tau2", "domains", "retail", "tasks.json")

JUDGE_MODEL = "anthropic/zai.glm-5"
JUDGE_MAX_TOKENS = 1024
JUDGE_EFFORT = "low"
API_BASE = "http://127.0.0.1:8787"

# GLM-5 定价（configs/pricing.yaml v2026-11-26.4 zai.glm-5 段：input $1.00、
# output $3.20 /1M；无 cache 单价字段，cache read/write 退回 input 全价＝上界口径）
PRICE = {"input": 1.00, "output": 3.20, "cache_read": 1.00, "cache_write": 1.00}  # USD/1M


def load_trace():
    msgs, calls, asserts = {}, [], []
    with open(TRACE) as f:
        for line in f:
            r = json.loads(line)
            k = r["record_kind"]
            if k == "message":
                msgs.setdefault((r["task_id"], r["trial"]), []).append(r)
            elif k == "judge_call":
                calls.append(r)
            elif k == "assertion_eval":
                asserts.append(r)
    return msgs, calls, asserts


def replay_one(task, traj, nl, record_call):
    """用上游 evaluate_nl_assertions 构造 prompt 并真调 judge；返回判定列表。"""
    import tau2.evaluator.evaluator_nl_assertions as ev

    results = []
    orig = ev.generate

    def real_generate(model, messages, **kwargs):
        reply = orig(model=model, messages=messages, **kwargs)
        record_call(model, messages, kwargs, reply)
        return reply

    ev.generate = real_generate
    try:
        checks = ev.NLAssertionsEvaluator.evaluate_nl_assertions(traj, nl)
        results = [(c.nl_assertion, bool(c.met), c.justification) for c in checks]
    finally:
        ev.generate = orig
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--execute", action="store_true", help="真调 judge（默认 dry-run 只核 prompt）")
    ap.add_argument("--cap-usd", type=float, default=1.4)
    ap.add_argument("--run-id", default="")
    ap.add_argument("--out", default=os.path.join(REPO, "experiments", "m3-7-judge-probe-result.json"))
    args = ap.parse_args()

    from tau2.data_model.message import AssistantMessage, ToolMessage, UserMessage
    from tau2.data_model.tasks import Task
    from retail_lab.judge import _prompt_digest

    msgs, calls, asserts = load_trace()
    tasks = {t["id"]: Task.model_validate(t) for t in json.load(open(TASKS))}
    by_key = {(a["task_id"], a["trial"]): [] for a in asserts}
    for a in asserts:
        by_key[(a["task_id"], a["trial"])].append(a)
    for k in by_key:
        by_key[k].sort(key=lambda a: a["assertion_index"])

    def to_msg(m):
        if m["role"] == "assistant":
            return AssistantMessage.model_construct(role="assistant", content=m["content"])
        if m["role"] == "user":
            return UserMessage.model_construct(role="user", content=m["content"])
        return ToolMessage.model_construct(role="tool", content=m["content"], id=m.get("tool_call_id") or "x")

    # ---------- dry-run：零成本核验 prompt 可重建 ----------
    plan_rows, mismatch = [], []
    for c in calls:
        tid, trial = c["task_id"], c["trial"]
        ms = sorted(msgs[(tid, trial)], key=lambda r: r["turn_idx"])
        traj = [to_msg(m) for m in ms]
        nl = list(tasks[tid].evaluation_criteria.nl_assertions)
        prompt_digest = probe_prompt_digest(traj, nl)
        ok = prompt_digest == c["prompt_sha256"]
        if not ok:
            mismatch.append((tid, trial))
        plan_rows.append({"task_id": tid, "trial": trial, "call_id": c["call_id"],
                          "prompt_sha256": prompt_digest, "replay_ok": ok})

    print(f"prompt replay verify: {sum(r['replay_ok'] for r in plan_rows)}/{len(calls)} match; mismatch={mismatch}")
    if not args.execute:
        json.dump({"run_id": args.run_id, "mode": "dry_run_verify", "verified": plan_rows},
                  open(args.out, "w"), ensure_ascii=False, indent=1)
        print("dry-run only; no paid calls. result →", args.out)
        return

    if mismatch:
        print(f"ABORT: {len(mismatch)} prompt(s) 不可复算，不执行付费重放", file=sys.stderr)
        sys.exit(2)

    # ---------- execute ----------
    import litellm  # noqa
    # 与原生 judge 完全一致的路由：apply_judge_override 把上游默认 judge
    # （gpt-5.4-mini）换成 GLM-5 网关（无此前 B 组 run 会 400）。
    from retail_lab.judge import apply_judge_override
    override = apply_judge_override(
        model=JUDGE_MODEL,
        args={"reasoning_effort": JUDGE_EFFORT, "max_tokens": JUDGE_MAX_TOKENS,
              "api_base": API_BASE},
        base_url=API_BASE,
    )
    print("judge override applied:", override["model"], override["args"])
    spent = 0.0
    flips = []          # assertion-level flips
    call_rows = []
    from tau2.evaluator import evaluator_nl_assertions as ev

    def record_call(model, messages, kwargs, reply):
        nonlocal spent
        usage = getattr(reply, "usage", None) or {}
        raw = getattr(reply, "raw_data", None) or {}
        det = ((raw.get("usage") or {}).get("prompt_tokens_details") or {})
        it = usage.get("prompt_tokens") or 0
        ot = usage.get("completion_tokens") or 0
        cr = det.get("cached_tokens") or 0
        cw = det.get("cache_write_tokens") or 0
        cost = (it * PRICE["input"] + (it - cr - cw) * 0 + cr * PRICE["cache_read"]
                + cw * PRICE["cache_write"] + ot * PRICE["output"]) / 1e6
        # cache_write 与 input 不重复计价：anthropic 口径 input=未缓存部分
        cost = ((it - cr - cw) * PRICE["input"] + cr * PRICE["cache_read"]
                + cw * PRICE["cache_write"] + ot * PRICE["output"]) / 1e6
        spent += cost
        call_rows.append({"tokens": {"input": it, "output": ot, "cached_read": cr, "cache_write": cw},
                          "cost_usd": round(cost, 7)})

    run_id = args.run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-m3-7-judge-probe"
    # judge key 只从环境变量注入（retail_lab.judge 的 _resolve_api_key 机制）
    assert "KARE_GATEWAY_KEY" in os.environ or "ANTHROPIC_API_KEY" in os.environ, \
        "judge key 未注入（KARE_GATEWAY_KEY/ANTHROPIC_API_KEY），拒绝付费调用"

    schema_errors = []
    for c in calls:
        tid, trial = c["task_id"], c["trial"]
        if spent > args.cap_usd:
            print(f"BUDGET STOP: spent ${spent:.4f} > cap ${args.cap_usd}", file=sys.stderr)
            break
        ms = sorted(msgs[(tid, trial)], key=lambda r: r["turn_idx"])
        traj = [to_msg(m) for m in ms]
        nl = list(tasks[tid].evaluation_criteria.nl_assertions)
        orig_asserts = by_key[(tid, trial)]
        results = None
        last_exc = None
        # plan guard：schema/JSON 失败最多重试 1 次并计入 cap；再失败记 schema_error 停
        for attempt in (1, 2):
            try:
                results = replay_one(tasks[tid], traj, nl, record_call)
                last_exc = None
                break
            except Exception as exc:  # noqa
                last_exc = exc
        if results is None:
            schema_errors.append({"task_id": tid, "trial": trial,
                                  "error": f"{type(last_exc).__name__}: {last_exc}"})
            print(f"schema_error task={tid} trial={trial}: {last_exc}", file=sys.stderr)
            break  # 按纪律：异常立即停
        # 断言级配对：按 expectedOutcome 文本匹配原判
        new_by_text = {r[0]: r for r in results}
        for oa in orig_asserts:
            new = new_by_text.get(oa["assertion_text"])
            if new is None:
                flips.append({"task_id": tid, "trial": trial, "type": "missing_in_new",
                              "assertion": oa["assertion_text"][:80], "orig": oa["met"]})
                continue
            if bool(new[1]) != bool(oa["met"]):
                flips.append({"task_id": tid, "trial": trial, "type": "verdict_flip",
                              "assertion": oa["assertion_text"][:80],
                              "orig": oa["met"], "new": bool(new[1]),
                              "new_justification": (new[2] or "")[:300]})

    n_assert = sum(len(v) for v in by_key.values())
    n_flip = len([f for f in flips if f["type"] == "verdict_flip"])
    flip_rate = n_flip / max(n_assert, 1)
    if schema_errors:
        verdict = "aborted_schema_error"
    else:
        verdict = ("stable" if n_flip <= 2 else
                   "noise" if n_flip <= 4 else "unstable_stop")
    out = {
        "run_id": run_id, "executed": True,
        "n_calls": len(call_rows), "n_assertions": n_assert,
        "flips": flips, "n_flips": n_flip,
        "assertion_flip_rate": round(flip_rate, 4),
        "trial_level": sorted({(f["task_id"], f["trial"]) for f in flips}),
        "schema_errors": schema_errors,
        "spent_usd": round(spent, 6), "cap_usd": args.cap_usd,
        "verdict": verdict,
        "calls": call_rows,
        "judge_config": {"model": JUDGE_MODEL, "max_tokens": JUDGE_MAX_TOKENS,
                          "reasoning_effort": JUDGE_EFFORT, "api_base": API_BASE},
    }
    json.dump(out, open(args.out, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ("n_calls", "n_assertions", "n_flips",
                                           "assertion_flip_rate", "spent_usd", "verdict")},
                     ensure_ascii=False))
    print("result →", args.out)


def probe_prompt_digest(traj, nl):
    """零成本复算 judge prompt_sha256（拦截 generate）。"""
    import tau2.evaluator.evaluator_nl_assertions as ev
    from retail_lab.judge import _prompt_digest as _pd

    captured = []

    def fake_generate(model, messages, **kwargs):
        captured.append(list(messages))
        class R:
            content = '{"results":[]}'
        return R()

    orig = ev.generate
    ev.generate = fake_generate
    try:
        ev.NLAssertionsEvaluator.evaluate_nl_assertions(traj, nl)
    finally:
        ev.generate = orig
    return _pd(captured[0]) if captured else None


if __name__ == "__main__":
    main()
