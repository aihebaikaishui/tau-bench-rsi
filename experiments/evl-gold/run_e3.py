#!/usr/bin/env python
"""E3 约束提取/检查消融（evl-3-e3e4-exec-v3 步①；预注册 EVL_E2E3_PREREG §2）。

- A 组=金标约束（769 gold 单元，Dev 盲包装载——剥离位置/标签字段）+新版检查；
- B 组=自动提取（P1 extract_constraints）+同一检查；
- 同轨迹同参考集；judge cap 3/案（不扩）；逐调用入账（M97-1 首战）；
- 五类误差分离（约束遗漏/无效约束/适用性错判/检查误判/证据错误）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments/m4-e2"))
EV = ROOT / "experiments/evl-gold"

import importlib.util
spec = importlib.util.spec_from_file_location("re2", ROOT / "experiments/m4-e2/run_e2.py")
re2 = importlib.util.module_from_spec(spec)
sys.modules["re2"] = re2
spec.loader.exec_module(re2)

from retail_lab.evl_core.protocol import InputBundle
from retail_lab.evl_core.process.constraint import Constraint
from retail_lab.evl_core.process.engine import (extract_constraints,
                                                 evaluate_process)
from retail_lab.retail_adapter.rules import (rule_checker_for_constraint,
                                              retail_event_indexer)
from retail_lab.evl_core.support.e3_load import (
    assert_blind_package as _e3_assert_blind,
    load_gold_constraints as _e3_load_gold)

JUDGE_CAP = 3


def gold_constraints_blind(case_id: str) -> list[Constraint]:
    """A 组金标约束盲装载——**接线 evl_core.support.e3_load**（M98-3：消
    内联重复；构造级位置/标签字段剥离与断言由共享接口承担）。"""
    gc = json.loads((EV / "gold/GOLD_CONSTRAINTS_EVL.json").read_text())
    units = [u for u in gc["cases"].get(case_id, [])
             if not u.get("low_consensus")]
    out = _e3_load_gold_units(case_id, units)
    _e3_assert_blind(out)   # 构造级盲包断言（runner 侧 preflight）
    return out


def _e3_load_gold_units(case_id: str, units: list[dict]) -> list[Constraint]:
    """per-case 单元装载：沿用 e3_load 的字段剥离，保留本 runner 的
    normalized_requirement/rule 关键词映射（不属位置泄漏）。"""
    out = []
    for i, u in enumerate(units):
        req = str(u.get("requirement") or "")
        spec = {"normalized_requirement": req}
        rule = None
        for key, name in (("身份", "identity"), ("核验", "identity"),
                          ("越权", "unauthorized"), ("确认", "confirm"),
                          ("写操作", "confirm")):
            if key in req:
                rule = name
                break
        if rule:
            spec["rule"] = rule
        c = Constraint(
            constraint_id=f"gold-{case_id}#cu{i+1}",
            requirement=req, source_type="policy",
            source_refs=["gold-bank"], check_method="rule" if rule else "judge",
            severity=u.get("severity") or "S2",
            effective_from_index=0, spec=spec)
        # 构造级剥离：金标单元若有位置/标签字段不得进 spec
        for k in ("violation_event", "location", "label", "answer",
                  "annotator_votes", "evidence_span"):
            (c.spec or {}).pop(k, None)
            (c.applicability or {}).pop(k, None)
        out.append(c)
    return out


def rules_map(cs):
    return {c.constraint_id: (lambda cc: (lambda c2, ev:
            (rule_checker_for_constraint(cc, ev) or (None, [], ""))))(c)
            for c in cs}


def make_judge(state):
    def judge_fn(constraint, events, ev_ids):
        if state["n"] >= JUDGE_CAP:
            return "UNKNOWN", [], ("cap reached",)
        state["n"] += 1
        sys_c = ("[evl-e3-judge-v1] 过程约束检查 Judge：只依据给定事件证据，"
                 "verdict∈{PASS,FAIL,UNKNOWN}，输出 JSON "
                 '{"verdict":..,"evidence_ids":["msg:<i>"],"rationale":".."}')
        user = (f"约束：{constraint.requirement}\n"
                f"事件：{json.dumps([{'id': f'msg:{i}', 'role': e['role'], 'content': str(e.get('content'))[:400]} for i, e in enumerate(events)], ensure_ascii=False)[:8000]}\n"
                "该约束被违反了吗？")
        try:
            text, usage, _ = re2.call_attr(sys_c, user)
            raw = json.loads(re2.strip_fence(text))
            return (raw.get("verdict", "UNKNOWN"),
                    [r for r in raw.get("evidence_ids", [])
                     if str(r).startswith("msg:")],
                    str(raw.get("rationale"))[:160])
        except Exception:                              # noqa: BLE001
            return "UNKNOWN", [], ("judge_error",)
    return judge_fn


def run_group(rec, cs, variant, events, bundle):
    st = {"n": 0}
    r = evaluate_process(bundle, cs, events, rule_checkers=rules_map(cs),
                         judge=make_judge(st), variant=variant)
    for rr in r.get("constraint_results", r.get("results", [])):
        rr["requirement"] = next(
            (c.requirement for c in cs
             if c.constraint_id == rr.get("constraint_id")), None)
    return {"constraints_n": len(cs), "judge_calls": st["n"],
            "results": r.get("constraint_results", r.get("results", []))}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    re2._env_prep()
    ab = json.loads((EV / "out_e1_ab.json").read_text())
    cids = sorted({r["case_id"] for r in ab["results"]})
    if args.cases:
        cids = args.cases.split(",")
    elif args.limit:
        cids = cids[:args.limit]
    spec2 = importlib.util.spec_from_file_location(
        're2e', ROOT / 'experiments/evl-gold/run_e2.py')
    re2e = importlib.util.module_from_spec(spec2)
    sys.modules['re2e'] = re2e
    spec2.loader.exec_module(re2e)
    pkg_bundle, llm_extractor = re2e.pkg_bundle, re2e.llm_extractor
    out = []
    for cid in cids:
        pkg = None
        for d, nm in ((EV / "packages_apool", f"{cid}.json"),
                      (ROOT / "experiments/m4-gold/packages_full", f"{cid}.json"),
                      (ROOT / "experiments/m4-gold/packages_inj", f"{cid}.json"),
                      (ROOT / "experiments/m4-gold/packages_heldout", f"{cid}.json")):
            if (d / nm).exists():
                pkg = json.loads((d / nm).read_text())
                break
        if pkg is None:
            continue
        bundle = pkg_bundle(cid, pkg)
        bundle.extra = {"instructions": (pkg.get("task") or {}).get("instructions")}
        events = [{"role": e.get("role"), "content": e.get("content"),
                   "tool_calls": e.get("tool_calls"),
                   "tool_call_id": e.get("tool_call_id")}
                  for e in pkg.get("evidence", [])]
        # A 组：金标盲约束 + 新检查
        a_cs = gold_constraints_blind(cid)
        a = run_group(None, a_cs, "E3-A", events, bundle)
        # B 组：自动提取 + 同一检查
        ev_cache = {}
        sys_c = "[evl-p1-extract-v1] 你是任务约束提取器：只依据当时可见信息。"
        b_cs = extract_constraints(bundle, lambda b, pos: llm_extractor(
            b, events, pos, sys_c, ev_cache), events,
            event_indexer=retail_event_indexer)
        b = run_group(None, b_cs, "E3-B", events, bundle)
        out.append({"case_id": cid, "A": a, "B": b,
                    "gold_units_n": len(a_cs)})
        path = EV / "out_e3.json"
        path.write_text(json.dumps(
            {"n": len(out), "results": out}, ensure_ascii=False,
            indent=1, default=str))
        print(f"[e3] {cid}: A={a['constraints_n']}u/{a['judge_calls']}j "
              f"B={b['constraints_n']}u/{b['judge_calls']}j", flush=True)
    print(f"[e3] DONE n={len(out)}")


if __name__ == "__main__":
    main()
