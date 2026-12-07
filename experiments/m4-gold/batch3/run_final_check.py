#!/usr/bin/env python
"""M4-1 批 3 held-out 终检：EV2 MajorityJudgeLayer(k=3) vs gold-heldout。

真实+注入分开统计；held-out 不调优只检验。产物 batch3/ev2_final/。
"""
from __future__ import annotations

import json
import os
import sys
import time
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "upstream" / "tau2-bench" / "src"))
B3 = ROOT / "experiments/m4-gold/batch3"
OUT = B3 / "ev2_final"
OUT.mkdir(exist_ok=True)
CAP_USD = 8.0

spec = importlib.util.spec_from_file_location("nd_m2", ROOT / "experiments/m2-5/nine_dim_m2.py")
nd = importlib.util.module_from_spec(spec); spec.loader.exec_module(nd); nd.patch_globals()
import retail_lab.m4_evaluator.judge as jm
from retail_lab.m4_evaluator.judge import MajorityJudgeLayer


def make_judge_fn():
    def judge_fn(dimension, messages, evidence_ids):
        rub = jm.RUBRIC.get(dimension, "")
        lines = [f"[m4-judge-k3][{jm.PROMPT_VERSION}] 维度 {dimension} rubric: {rub}",
                 f"有效证据 ID 池（只能引用这些 ID）：{evidence_ids}",
                 "证据（每条带 evidence_id）:"]
        for m, eid in zip(messages, evidence_ids):
            lines.append(f"- [{eid}] role={m.get('role')} "
                         f"content={str(m.get('content'))[:4000]!r} "
                         f"tool_calls={m.get('tool_calls')} "
                         f"tool_call_id={m.get('tool_call_id')}")
        lines.append("要求：verdict∈{PASS,FAIL,UNKNOWN}；evidence_ids 只能从上面有效池引用；"
                     "证据不足记 UNKNOWN 不得臆断；FAIL 必须给语义依据。"
                     "只输出 JSON：{\"verdict\": \"PASS|FAIL|UNKNOWN\", \"evidence_ids\": [...], \"rationale\": \"...\"}")
        resp = nd.m1.call_model(f"M4 judge [{jm.PROMPT_VERSION}]", "\n".join(lines))
        text = nd.m1.strip_fence(resp.choices[0].message.content)
        usage = dict(resp.usage) if isinstance(resp.usage, dict) else getattr(resp.usage, "__dict__", {})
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
    return judge_fn


def main():
    layer = MajorityJudgeLayer(make_judge_fn(), k=3)
    from retail_lab.m4_evaluator.deterministic import run_deterministic
    from retail_lab.m4_evaluator import fusion as fusion_mod
    import dataclasses
    pkgs = ROOT / "experiments/m4-gold/packages_heldout"
    results, spent = [], 0.0
    out_path = OUT / "ev2_final_results.json"
    if out_path.exists():
        prev = json.loads(out_path.read_text())
        results = prev.get("results") or []
        spent = float(prev.get("summary", {}).get("cost_usd") or 0)
    done = {r["case_id"] for r in results}
    for p in sorted(pkgs.glob("*.json")):
        c = json.loads(p.read_text())
        cid = c["case_id"]
        if cid in done:
            continue
        msgs = [{"role": e["role"], "content": e["content"],
                 "tool_calls": e.get("tool_calls"),
                 "tool_call_id": e.get("tool_call_id")}
                for e in c["evidence"] if e["role"] in ("assistant", "user", "tool")]
        eids = [e["evidence_id"] for e in c["evidence"]
                if e["role"] in ("assistant", "user", "tool")]
        # official reward
        if cid.startswith("inj-"):
            inj_id = cid.replace("inj-", "")
            cell = json.loads((B3 / "injections" / f"{cid}.json").read_text())
        else:
            t, tr = cid.split("b4p-")[1].split("-t")
            cell = json.loads((B3 / "cells" / f"b4plus-{t}-t{tr}.json").read_text())
        official = cell["reward"]
        det = run_deterministic(msgs)
        det_plain = {"subcriteria": [dataclasses.asdict(s) if dataclasses.is_dataclass(s) else s
                                     for s in det["subcriteria"]],
                     "defects": [dataclasses.asdict(d) if dataclasses.is_dataclass(d) else d
                                for d in det["defects"]]}
        judge_out = {}
        t0 = time.perf_counter()
        ccost = 0.0
        for dim in ("D1", "D2", "D3", "D4", "D5", "D6", "D8", "D9"):
            r = layer.evaluate_majority(dim, msgs, eids)
            if r:
                # 兼容层：多数结果顶层补 evidence_ids（取多数票并集）——
                # fusion S0 升级条件（rationale+evidence_ids）依赖；
                # rationale 保留多数摘要但 evidence_ids 从 votes 聚合
                votes = r.get("votes") or []
                if votes and not r.get("evidence_ids"):
                    _ids = []
                    for v in votes:
                        for e in v.get("evidence_ids") or []:
                            if e not in _ids:
                                _ids.append(e)
                    r["evidence_ids"] = _ids
                judge_out[dim] = r
                ccost += sum(v.get("cost_usd", 0) for v in (r.get("votes") or []))
            if spent + ccost > CAP_USD:
                print(f"[final] cap guard {spent + ccost:.4f} > {CAP_USD} 停")
                json.dump({"summary": {"n": len(results), "cost_usd": round(spent, 7)},
                          "results": results}, open(out_path, "w"), ensure_ascii=False, indent=1)
                return 4
        fused = fusion_mod.fuse(det, judge_out, official_reward=official)
        # M85-1 口径：classify 消费 fused["defects"]（含 judge 升级的 S0 缺陷）
        cls = fusion_mod.classify(fused["dimensions"], fused["defects"])
        rec = {"case_id": cid, "official_reward": official,
               "deterministic": det_plain, "judge": judge_out,
               "fused_dims": {k: (dataclasses.asdict(v) if dataclasses.is_dataclass(v) else v)
                              for k, v in fused["dimensions"].items()},
               "classify": cls[0].value if isinstance(cls, tuple) and hasattr(cls[0], "value") else str(cls),
               "classify_reason": str(cls[1]) if isinstance(cls, tuple) and len(cls) > 1 else "",
               "cost_usd": round(ccost, 7),
               "latency_s": round(time.perf_counter() - t0, 3)}
        results.append(rec)
        spent += ccost
        out_path.write_text(json.dumps(
            {"summary": {"n": len(results), "cost_usd": round(spent, 7)},
             "results": results}, ensure_ascii=False, indent=1))
        print(f"[final] {cid}: case={rec['classify']} ${ccost:.4f} "
              f"({time.perf_counter()-t0:.0f}s)")
    print(f"[final] DONE n={len(results)} spent=${spent:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
