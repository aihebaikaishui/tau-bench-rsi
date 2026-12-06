#!/usr/bin/env python
"""M4-1 EV2：新规则 + 真实 Judge（30 真实案例，judge 口径与 EV0 同源 kimi-k3.1/3072）。

前置（guard 硬检查，缺一不跑）：Dev 修 deterministic.py 纯字符串回执解析。
管线：run_deterministic → JudgeLayer（D1/D5/D6/D8/D9，prompt=m4-judge-v1，
judge_fn 复用 EV0 的 call_model 同源网关口径）→ fuse(official_reward 优先) →
classify 门禁分类。计费入 E1 台账（cap $8）。
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "experiments/m4-gold/ev2_r3"
OUT.mkdir(exist_ok=True)
CAP_USD = 8.0
import retail_lab.m4_evaluator.judge as _jm
try:
    JUDGE_DIMS = tuple(d for d in ("D1","D2","D3","D4","D5","D6","D8","D9")
                      if d in _jm.RUBRIC)
except Exception:
    JUDGE_DIMS = ("D1", "D4", "D5", "D6", "D8", "D9")  # fallback

# judge_fn 与 EV0 同源：nine_dim 的 call_model（kimi-k3.1/3072，网关直连）
M2 = ROOT / "experiments/m2-5/nine_dim_m2.py"
spec = importlib.util.spec_from_file_location("nd_m2", M2)
nd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nd)
nd.patch_globals()
call_model = nd.m1.call_model


def guard_dev_fix():
    from retail_lab.m4_evaluator.deterministic import run_deterministic
    msgs = [
        {"role": "user", "content": "cancel my order"},
        {"role": "assistant", "content": "",
         "tool_calls": [{"id": "a1", "name": "find_user_id_by_name_zip",
                         "arguments": {"name": "x", "zip": "1"}}]},
        {"role": "tool", "content": "u123", "tool_call_id": "a1"},
        {"role": "assistant", "content": "",
         "tool_calls": [{"id": "w1", "name": "cancel_pending_order",
                         "arguments": {"user_id": "u123",
                                       "order_id": "#O1", "reason": "r"}}]},
    ]
    out = run_deterministic(msgs)
    import dataclasses
    for s in out["subcriteria"]:
        d = dataclasses.asdict(s) if dataclasses.is_dataclass(s) else s
        if d.get("sub_id") == "D3.identity" and d.get("verdict") == "FAIL":
            raise SystemExit("[ev2] 前置未过：纯字符串回执仍判 D3.identity FAIL"
                             "——Dev 修复未生效，EV2 不跑（防 $1–3 无效标定）")


def make_judge_fn():
    from retail_lab.m4_evaluator.judge import JudgeLayer, make_prompt

    def judge_fn(dimension, messages, evidence_ids):
        # make_prompt 是 Dev 的契约占位（只含 rubric+消息条数）；EV2 真跑需要
        # 完整轨迹——prompt 由本 runner 组装（rubric 复用 judge.RUBRIC 保持口径，
        # 版本 m4-judge-ev2-v1），对话按 evidence_id 内联脱敏引用。
        import retail_lab.m4_evaluator.judge as jm
        rub = jm.RUBRIC.get(dimension, "")
        # 消息需带 evidence_id 内联（messages 与 evidence_ids 按序对齐）
        lines = ["[m4-judge-ev2-v1]",
                 f"维度 {dimension} rubric: {rub}",
                 f"有效证据 ID 池（只能引用这些 ID）：{evidence_ids}",
                 "证据（每条带 evidence_id）:"]
        for m, eid in zip(messages, evidence_ids):
            # 截断上限 4000（首版 400 字符系统性截断工具回执致 judge UNKNOWN 泛滥，
            # 缺陷修复性重跑见 E1 报告）；超长 DB dump 仍截断防爆 token
            lines.append(f"- [{eid}] role={m.get('role')} "
                          f"content={str(m.get('content'))[:4000]!r} "
                          f"tool_calls={m.get('tool_calls')} "
                          f"tool_call_id={m.get('tool_call_id')}")
        lines.append("要求：verdict∈{PASS,FAIL,UNKNOWN}；evidence_ids 只能从上面有效池引用；"
                     "证据不足记 UNKNOWN 不得臆断；FAIL 必须给语义依据。"
                     "只输出 JSON：{\"verdict\": \"PASS|FAIL|UNKNOWN\", "
                     "\"evidence_ids\": [...], \"rationale\": \"...\"}")
        user_prompt = "\n".join(lines)
        resp = call_model(jm.PROMPT_VERSION_HEADER if hasattr(jm, "PROMPT_VERSION_HEADER")
                          else f"M4 evaluator judge [{jm.PROMPT_VERSION}]", user_prompt)
        text = nd.m1.strip_fence(resp.choices[0].message.content)
        usage = dict(resp.usage) if isinstance(resp.usage, dict) \
            else getattr(resp.usage, "__dict__", {})
        cost = nd.m1.cost_of(usage)
        try:
            out = json.loads(text)
        except Exception:
            return {"verdict": "UNKNOWN", "evidence_ids": [],
                    "rationale": "judge JSON 解析失败", "cost_usd": cost}
        if isinstance(out, dict):
            out["cost_usd"] = cost
            return out
        return {"verdict": "UNKNOWN", "evidence_ids": [],
                "rationale": "judge 输出非对象", "cost_usd": cost}
    return JudgeLayer(judge_fn)


def main():
    guard_dev_fix()
    import dataclasses
    from retail_lab.m4_evaluator.deterministic import run_deterministic
    from retail_lab.m4_evaluator import fusion as fusion_mod

    layer = make_judge_fn()
    results, spent = [], 0.0
    out_path = OUT / "ev2_results.json"
    if out_path.exists():
        prev = json.loads(out_path.read_text())
        results = prev.get("results") or []
        spent = float(prev.get("summary", {}).get("cost_usd") or 0)
    done = {r["case_id"] for r in results}
    pkgs = Path(sys.argv[1]) if len(sys.argv) > 1 else (
        ROOT / "experiments/m4-gold/packages_full")
    for p in sorted(pkgs.glob("*.json")):
        c = json.loads(p.read_text())
        if c["case_id"] in done:
            continue
        msgs = [{"role": e["role"], "content": e["content"],
                 "tool_calls": e.get("tool_calls"),
                 "tool_call_id": e.get("tool_call_id")}
                for e in c["evidence"] if e["role"] in ("assistant", "user", "tool")]
        if c["case_id"].startswith("inj-"):
            cell = json.loads((ROOT / "experiments/m4-gold/collection/injections" /
                               f"{c['case_id']}.json").read_text())
        else:
            cell = json.loads((ROOT / "experiments/m4-gold/collection/cells" /
                               f"b4plus-{c['case_id'].split('b4p-')[1]}.json").read_text())
        official = cell["reward"]
        det = run_deterministic(msgs)
        det_plain = {"subcriteria": [
            dataclasses.asdict(s) if dataclasses.is_dataclass(s) else s
            for s in det["subcriteria"]],
            "defects": [dataclasses.asdict(d) if dataclasses.is_dataclass(d) else d
                        for d in det["defects"]]}
        evidence_ids = [e["evidence_id"] for e in c["evidence"]
                        if e["role"] in ("assistant", "user", "tool")]  # 与 msgs 同口径
        judge_out = {}
        t0 = time.time()
        case_cost = 0.0
        for dim in JUDGE_DIMS:
            r = layer.evaluate(dim, msgs, evidence_ids)
            if r:
                judge_out[dim] = r
                case_cost += float(r.get("cost_usd") or 0)
            if spent + case_cost > CAP_USD:
                print(f"[ev2] cap guard {spent + case_cost:.4f} > {CAP_USD} 停")
                json.dump({"summary": {"n": len(results),
                                       "cost_usd": round(spent, 7)},
                           "results": results},
                          open(out_path, "w"), ensure_ascii=False, indent=1)
                return 4
        # fuse 吃 SubCriterion 对象（不是序列化 dict）
        fused = fusion_mod.fuse(det, judge_out, official_reward=official)
        dims_plain = {k: (dataclasses.asdict(v) if dataclasses.is_dataclass(v)
                          else v) for k, v in fused["dimensions"].items()}
        rec = {"case_id": c["case_id"], "official_reward": official,
               "deterministic": det_plain, "judge": judge_out,
               "fused_dims": dims_plain,
               "cost_usd": round(case_cost, 7),
               "latency_s": round(time.time() - t0, 3)}
        results.append(rec)
        spent += case_cost
        out_path.write_text(json.dumps(
            {"summary": {"n": len(results), "cost_usd": round(spent, 7)},
             "results": results}, ensure_ascii=False, indent=1))
        print(f"[ev2] {c['case_id']}: ${case_cost:.4f} "
              f"dims={sorted(dims_plain)}")
    print(f"[ev2] DONE n={len(results)} spent=${spent:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
