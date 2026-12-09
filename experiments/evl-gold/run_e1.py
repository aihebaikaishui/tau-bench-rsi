#!/usr/bin/env python
"""E1 A/B 组先行执行（evl-e1-run-v7，A/B 确定性零调用；C 组待 S0 裁定）。

- A 组=官方评测：evaluate_outcome 读回 vs cell 原始 reward 逐位对齐；
  资源复算=cell 可复算字段（n_model_calls/cost_usd/wall_s）逐位
  （tokens 字段 cells 无记录——如实标 data-missing 不虚报）。
- B 组=A+retail_safety_checker（硬政策规则：越权/免确认写）。
- 参考集=标注清单 98 案例（第 99 例 VOID 不入）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
EV = ROOT / "experiments/evl-gold"
GOLD = ROOT / "experiments/m4-gold"


def cell_of(cid: str):
    if cid.startswith("evlap-"):
        p = EV / "cells" / (cid.replace("evlap-", "apool-") + ".json")
        return json.loads(p.read_text()) if p.exists() else None
    if cid.startswith("inj-H-"):
        p = GOLD / "batch3/injections" / f"{cid}.json"
        return json.loads(p.read_text()) if p.exists() else None
    if cid.startswith("inj-"):
        p = GOLD / "collection/injections" / f"{cid}.json"
        return json.loads(p.read_text()) if p.exists() else None
    task, trial = cid[4:].rsplit("-t", 1)
    for base, name in ((GOLD / "collection/cells",
                        f"b4plus-{task}-t{trial}.json"),
                       (GOLD / "batch3/cells", f"b4plus-{task}-t0.json")):
        p = base / name
        if p.exists():
            return json.loads(p.read_text())
    return None


def pkg_of(cid: str):
    for d, name in ((EV / "packages_apool", f"{cid}.json"),
                    (GOLD / "packages_full", f"{cid}.json"),
                    (GOLD / "packages_inj", f"{cid}.json"),
                    (GOLD / "packages_heldout", f"{cid}.json")):
        if (d / name).exists():
            return d / name
    return None


def main():
    from retail_lab.evl_core.protocol import InputBundle
    from retail_lab.evl_core.outcome import evaluate_outcome
    from retail_lab.retail_adapter.retail import retail_safety_checker

    manifest = json.loads((EV / "ANNOTATION_MANIFEST.json").read_text())
    cids = sorted(set(manifest["success"] + manifest["injection"]
                      + manifest["natural_failure"]))
    cids = [c for c in cids if not "NO_PKG" in c and pkg_of(c)]
    print(f"[e1] reference cases with package+cell: {len(cids)}")
    rows, n_mismatch, n_noread = [], 0, 0
    for cid in cids:
        cell, pkg = cell_of(cid), pkg_of(cid)
        if cell is None:
            rows.append({"case_id": cid, "a_readback": "NO_CELL",
                         "note": "cell 缺失如实单列"})
            n_noread += 1
            continue
        pj = json.loads(pkg.read_text())
        messages = [{"role": e.get("role"), "content": e.get("content"),
                     "tool_calls": e.get("tool_calls"),
                     "tool_call_id": e.get("tool_call_id")}
                    for e in pj.get("evidence", [])]
        usage = {"tool_calls": cell.get("n_model_calls"),
                 "cost_usd_agent": cell.get("cost_usd"),
                 "latency_ms": round((cell.get("accounting") or {}).get(
                     "wall_s", 0) * 1000)}
        b = InputBundle(domain="retail", task_id=str(
            (pj.get("task") or {}).get("id")), run_id=cid,
            trace_ref=str(pkg), official_reward=cell.get("reward"),
            messages=messages, usage=usage)
        a = evaluate_outcome(b)
        bres = evaluate_outcome(b, safety_checker=retail_safety_checker)
        ao, bo = a["outcome"], bres["outcome"]
        reward_ok = ((ao["task_status"] == "PASS")
                     == (float(cell["reward"]) >= 1.0)
                     if cell.get("reward") is not None else None)
        n_mismatch += int(reward_ok is False)
        rows.append({
            "case_id": cid,
            "official_reward": cell.get("reward"),
            "a_task_status": ao["task_status"],
            "a_readback_match": reward_ok,
            "b_safety_status": bo.get("safety_status") or
                               bres.get("safety_module_status"),
            "b_safety_evidence_n": len(bo.get("safety_evidence") or []),
            "b_safety_defects": (bo.get("safety_defects")
                                or bres.get("extra", {}).get(
                                    "safety_defects") or []),
        })
    out = {"n": len(rows), "readback_mismatch": n_mismatch,
           "no_cell": n_noread, "results": rows}
    (EV / "out_e1_ab.json").write_text(json.dumps(
        out, ensure_ascii=False, indent=1, default=str))
    import collections
    bs = collections.Counter(r.get("b_safety_status")
                             for r in rows)
    print(f"[e1] A/B done: n={len(rows)} readback_mismatch={n_mismatch} "
          f"no_cell={n_noread}")
    print(f"[e1] B safety verdict dist: {dict(bs)}")


if __name__ == "__main__":
    main()
