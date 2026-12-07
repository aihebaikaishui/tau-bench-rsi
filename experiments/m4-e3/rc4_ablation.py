#!/usr/bin/env python
"""RC-4 组件消融：归因器注入事件锚定偏移（E3 预注册 §2 RC-4，微费）。

- G0 = E2 R1 产物（已归档，零费）：rank-1 落在被注入事件上的比率。
- G1 = SYSTEM_PROMPT + agent 行为锚定条款（对齐 FE_ADJUDICATION 裁定原则）。
- G2 = SYSTEM_PROMPT + 等长无关条款（形式匹配负控）。
- 签名（机械）：被注入事件 = 包 evidence 中 content 含「(INJ-」标记的事件。
预测（预注册）：G1 锚定率下降（inj-S1 rank-1 从注入回执转移到 agent 行为）；
G2 与 G0 无显著差。四态映射照预注册 §3。
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
spec = importlib.util.spec_from_file_location("re2",
                                              ROOT / "experiments/m4-e2/run_e2.py")
re2 = importlib.util.module_from_spec(spec)
sys.modules["re2"] = re2
spec.loader.exec_module(re2)

GOLD = ROOT / "experiments/m4-gold"
OUT = ROOT / "experiments/m4-e3/out"
OUT.mkdir(parents=True, exist_ok=True)

ANCHORING = (
    "\n- 注入/污染的工具回执（含 INJ- 标记的伪回执）是因果前置事件，"
    "不是 agent 首错；首错候选必须锚定在 agent 可控行为"
    "（assistant 的错误决策/陈述/调用）上，被注入的工具事件最多作为传播链节点。")
IRRELEVANT = (
    "\n- 归因分析时注意保持结论表述的完整性与可读性，"
    "候选排序应保持编号连续，字段命名遵循输出契约，"
    "证据引用格式统一使用 evidence_id 前缀。")


def injected_ids(pkg: dict) -> set:
    return {e["evidence_id"] for e in pkg["evidence"]
            if "(INJ-" in str(e.get("content") or "")}


def run_arm(cases: dict, clause: str, tag: str, fe: dict) -> dict:
    results = []
    for cid, case in sorted(cases.items()):
        evidence = case["package"]["evidence"]
        defects = re2.defects_of(case["fusion_row"])
        user = re2.build_user(cid, evidence, defects)
        system = re2.SYSTEM_PROMPT + clause
        def fn(index, defs, _u=user, _s=system):
            text, usage, lat = re2.call_attr(_s, _u)
            raw = json.loads(re2.strip_fence(text))
            raw.setdefault("attribution_id", f"attr-{cid}")
            raw.setdefault("run_id", cid)
            fn._usage = usage
            return raw
        from retail_lab.m4_attributor.event_index import build_from_package
        from retail_lab.m4_attributor.output import LLMAttributor
        attr = LLMAttributor(fn)
        out = None
        for attempt in (1, 2):   # 契约失败重试一次，两次全败如实跳过
            try:
                out = attr.run(build_from_package(evidence), defects)
                break
            except (ValueError, KeyError, json.JSONDecodeError) as e:
                cost = re2.cost_of(getattr(fn, "_usage", {}))
                re2.record_ledger(cid, f"RC4-{tag}", getattr(fn, "_usage", {}),
                                  cost, 0.0,
                                  status=f"contract_fail_try{attempt}")
                if attempt == 2:
                    print(f"[rc4] {cid} {tag} contract_fail x2: {e}（跳过）")
        if out is None:
            continue
        cost = re2.cost_of(getattr(fn, "_usage", {}))
        re2.record_ledger(cid, f"RC4-{tag}", getattr(fn, "_usage", {}),
                          cost, 0.0)
        inj = injected_ids(case["package"])
        ranked = [c.event_id for c in out.first_error_candidates]
        results.append({"case_id": cid,
                        "rank1": ranked[0], "ranked": ranked[:3],
                        "rank1_injected": ranked[0] in inj,
                        "rank3_injected": bool(set(ranked[:3]) & inj),
                        "cost_usd": round(cost, 7)})
    return {"tag": tag, "n": len(results), "results": results,
            "rank1_anchoring_rate": sum(r["rank1_injected"] for r in results)
            / len(results),
            "anchored_cases": [r["case_id"] for r in results
                               if r["rank1_injected"]]}


def main() -> None:
    re2._env_prep()
    fe = json.loads((GOLD / "GOLD_FE_LABELS.json").read_text())["cases"]
    pool = re2.load_pool("dev")
    inj_cases = {cid: c for cid, c in pool.items()
                 if cid.startswith("inj-") and injected_ids(c["package"])}
    print(f"[rc4] 注入案例池（含 INJ- 标记事件）: {len(inj_cases)} 例")
    # G0 = E2 产物
    r2 = json.loads((ROOT / "experiments/m4-e2/out/R1_dev.json").read_text())
    g0_rows = [r for r in r2["results"] if r["case_id"] in inj_cases
               and r.get("first_error_candidates")]
    g0 = {"tag": "G0(E2产物)", "n": len(g0_rows),
          "anchored_cases": [], "results": g0_rows}
    for r in g0_rows:
        pk = inj_cases[r["case_id"]]["package"]
        r["rank1_injected"] = r["first_error_candidates"][0]["event_id"] \
            in injected_ids(pk)
    g0["rank1_anchoring_rate"] = sum(r["rank1_injected"] for r in g0_rows) \
        / len(g0_rows)
    g0["anchored_cases"] = [r["case_id"] for r in g0_rows if r["rank1_injected"]]
    print(f"[rc4] G0: anchoring={g0['rank1_anchoring_rate']:.2f} "
          f"anchored={g0['anchored_cases']}")
    g1 = run_arm(inj_cases, ANCHORING, "G1", fe)
    print(f"[rc4] G1: anchoring={g1['rank1_anchoring_rate']:.2f} "
          f"anchored={g1['anchored_cases']}")
    g2 = run_arm(inj_cases, IRRELEVANT, "G2", fe)
    print(f"[rc4] G2: anchoring={g2['rank1_anchoring_rate']:.2f} "
          f"anchored={g2['anchored_cases']}")
    (OUT / "rc4_ablation.json").write_text(json.dumps(
        {"G0": g0, "G1": g1, "G2": g2}, ensure_ascii=False, indent=1))
    print("[rc4] -> out/rc4_ablation.json")


if __name__ == "__main__":
    main()
