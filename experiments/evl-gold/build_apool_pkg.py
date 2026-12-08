#!/usr/bin/env python
"""EVL A 池失败格案例包构建（复用 M4 build_case_package 组件，零付费）。"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/m4-gold"))
sys.path.insert(0, str(ROOT / "upstream/tau2-bench/src"))
import build_case_package as bcp          # noqa: E402  （POLICY/SUB_KEYS/SCHEMA/load_tasks）

EV = ROOT / "experiments/evl-gold"
OUT = EV / "packages_apool"


def build(task_id: str, trial: int) -> Path:
    task = bcp.load_tasks()[task_id]
    ck_dir = EV / "ck" / f"{task_id}-t{trial}" / f"task-{task_id}-trial-{trial}"
    cks = sorted(glob.glob(str(ck_dir / "ck-*.json")),
                 key=lambda p: int(p.rsplit("-", 1)[1].split(".")[0]))
    ck = json.loads(Path(cks[-1]).read_text())
    cell = json.loads((EV / "cells" / f"apool-{task_id}-t{trial}.json").read_text())
    evidence = []
    for i, m in enumerate(ck["messages"]):
        tcs = m.get("tool_calls")
        evidence.append({
            "evidence_id": f"ev-{i}-{m.get('role')}",
            "role": m.get("role"),
            "content": m.get("content"),
            "tool_calls": ([{"id": c.get("id"), "name": c.get("name"),
                             "arguments": c.get("arguments")} for c in tcs]
                           if isinstance(tcs, list) else
                           ([tcs] if tcs else None)),
            "tool_call_id": m.get("tool_call_id") or m.get("id"),
            "execution_status": None, "tool_error": None})
    case = {
        "case_id": f"evlap-{task_id}-t{trial}",
        "package_version": "evl-v1.0",
        "task_type": "operation",
        "task": {"id": task_id, "instructions": task.get("instructions"),
                 "kind": task.get("kind")},
        "policy_excerpt": bcp.POLICY.read_text(),
        "sub_keys": bcp.SUB_KEYS,
        "evidence": evidence,
        "final_state": {"evidence_id": "db-final",
                        "db_sha256": ck.get("db_sha256"),
                        "note": "EVL A 池自然失败格终态 sha；关键 DB 事实以工具回执为准"},
        "official_outcome": {
            "evidence_id": "reward-official",
            "reward": cell.get("reward"),
            "termination": cell.get("termination"),
            "note": "官方结果仅供对照，不得作为过程判定依据"},
        "pool": "A", "natural_failure": True,
        "annotation_schema": bcp.SCHEMA,
        "rubric_file": "EVL_DUAL_RUBRIC.md（随包提供）",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / f"{case['case_id']}.json"
    p.write_text(json.dumps(case, ensure_ascii=False, indent=1))
    return p


if __name__ == "__main__":
    import json as _j
    cells = [c for c in (EV / "cells").glob("apool-*.json")
             if _j.loads(c.read_text()).get("natural_failure")]
    for c in sorted(cells):
        d = _j.loads(c.read_text())
        ck_dir = EV / "ck" / f"{d['task_id']}-t{d['trial']}" / f"task-{d['task_id']}-trial-{d['trial']}"
        if not ck_dir.exists():
            print(f"SKIP {d['task_id']}:{d['trial']} (ck 误删事故，见 VOID_NOTE)")
            continue
        print(build(d["task_id"], d["trial"]))
    print(f"built {len(cells)} A-pool failure packages -> {OUT}")
