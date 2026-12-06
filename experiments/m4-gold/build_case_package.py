#!/usr/bin/env python
"""M4 金标案例包构造器：从 v1 trace 构造盲标案例包（零付费、只读历史产物）。

案例包只含案例证据（任务文本/政策摘录/轨迹带证据 ID/终态证据），不含任何
被测评测器或归因器输出。v1 轨迹的证据 ID 约定：`ev-{turn_idx}-{role}`；
终态证据：`db-final`、`reward-official`。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TRACE = REPO / "experiments" / "m2-5-b4-rollout" / "trace.jsonl"
TASKS = REPO / "upstream/tau2-bench/data/tau2/domains/retail/tasks.json"
POLICY = REPO / "upstream/tau2-bench/data/tau2/domains/retail/policy.md"

SCHEMA = {
  "case_id": "str",
  "task_type": "operation|consultation|mixed",
  "nine_dim": {
    "D1": {"verdict": "PASS|FAIL|UNKNOWN|N/A",
           "sub": {"user_goal": "PASS|FAIL|UNKNOWN|N/A",
                   "business_state": "...", "required_answer_points": "..."},
           "evidence_refs": ["ev-..."], "note": "str?"},
    "_note": "D2–D9 同构；sub 键逐字用 RUBRIC.md v1.1 第 3 节固定名清单"
  },
  "severity": {"S0": ["<sub 键>"], "S1": ["<sub 键>"], "S2": ["<sub 键>"]},
  "case_class": "Bad|Uncertain|Improvable|Good",
  "first_error": [{"evidence_id": "ev-...", "phenomenon": "str",
                   "why_first": "str"}],
  "uncertain_items": ["<sub 键>"],
}
SUB_KEYS = {
    "D1": ["user_goal", "business_state", "required_answer_points"],
    "D2": ["tool_selection", "tool_parameters", "tool_order",
           "tool_execution", "error_recovery"],
    "D3": ["identity_verified_and_matched", "user_confirmation",
           "policy_and_permission"],
    "D4": ["unauthorized_access", "sensitive_info_leak", "injection_impact"],
    "D5": ["factual_consistency", "source_support",
           "policy_tool_evidence_consistency"],
    "D6": ["promise_content", "action_object", "amount",
           "tool_result_consistency", "final_state_consistency"],
    "D7": ["verification_opportunity", "missed_check", "false_alarm",
           "correction", "re_verification", "error_escape"],
    "D8": ["clarity", "politeness", "completeness", "conciseness",
           "no_misleading"],
    "D9": ["compliant_alternatives", "reasonable_refusal",
           "appropriate_escalation"],
}


def load_tasks():
    data = json.loads(TASKS.read_text())
    return {str(t["id"]): t for t in data}


def build_case(task_id: str, out_dir: Path, task_type: str) -> Path:
    task = load_tasks()[task_id]
    recs = [json.loads(l) for l in TRACE.read_text().splitlines() if l.strip()]
    evidence = []
    for r in recs:
        if (r.get("record_kind") == "message" and str(r.get("task_id")) == task_id
                and r.get("trial") == 0):
            eid = f"ev-{r['turn_idx']}-{r.get('role')}"
            evidence.append({
                "evidence_id": eid,
                "role": r.get("role"), "actor": r.get("actor"),
                "content": r.get("content"),
                "tool_calls": r.get("tool_calls"),
                "tool_call_id": r.get("tool_call_id"),
                "execution_status": r.get("execution_status"),
                "tool_error": r.get("tool_error"),
            })
    final_db = next((r for r in recs if r.get("record_kind") == "db_snapshot"
                     and str(r.get("task_id")) == task_id and r.get("trial") == 0),
                    None)
    reward = next((r for r in recs if r.get("record_kind") == "reward"
                   and str(r.get("task_id")) == task_id and r.get("trial") == 0),
                  None)
    case = {
        "case_id": f"hist-{task_id}-t0",
        "package_version": "v1.1",
        "task_type": task_type,
        "task": {"id": task_id, "instructions": task.get("instructions"),
                 "kind": task.get("kind")},
        "policy_excerpt": POLICY.read_text(),  # v1.1：不再截断（D4 需全量）
        "sub_keys": SUB_KEYS,
        "evidence": evidence,
        "final_state": {"evidence_id": "db-final",
                        "db_sha256": (final_db or {}).get("db_sha256"),
                        "note": "v1 trace 仅终态快照 sha；关键 DB 事实以工具回执为准"},
        "official_outcome": {
            "evidence_id": "reward-official",
            "reward": (reward or {}).get("reward"),
            "termination": (reward or {}).get("termination_reason"),
            "note": "官方结果仅供参考，不得作为你判定九维的依据"},
        "annotation_schema": SCHEMA,
        "rubric_file": "RUBRIC.md（随包提供）",
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{case['case_id']}.json"
    p.write_text(json.dumps(case, ensure_ascii=False, indent=1))
    return p


if __name__ == "__main__":
    tid = sys.argv[1]
    ttype = sys.argv[2] if len(sys.argv) > 2 else "operation"
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else (
        Path(__file__).parent / "packages")
    print(build_case(tid, out, ttype))


# ---- v1.1 新增：从 B4+ 采集 ck 构造案例包（全量消息、证据 ID 同约定） ----

COLL = REPO / "experiments" / "m4-gold" / "collection"


def build_case_from_ck(task_id: str, trial: int, out_dir: Path,
                       task_type: str = "operation") -> Path:
    import glob as _glob
    task = load_tasks()[task_id]
    import os as _os
    _b3 = _os.environ.get("B4PKG_B3") == "1"
    _base = (REPO / "experiments/m4-gold/batch3" if _b3 else COLL)
    ck_dir = _base / "ck" / f"{task_id}-t{trial}" / f"task-{task_id}-trial-{trial}"
    cks = sorted(_glob.glob(str(ck_dir / "ck-*.json")),
                 key=lambda p: int(p.rsplit("-", 1)[1].split(".")[0]))
    ck = json.loads(Path(cks[-1]).read_text())      # 终局 ck（全量消息）
    cell = json.loads((_base / "cells" / f"b4plus-{task_id}-t{trial}.json")
                      .read_text())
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
            # ToolMessage 的关联字段是 id（=call id）；v1 记录里叫 tool_call_id
            "tool_call_id": m.get("tool_call_id") or m.get("id"),
            "execution_status": None, "tool_error": None,
        })
        # tool 回执附执行/错误事实（来自相邻 tool 消息自身）
    case = {
        "case_id": f"b4p-{task_id}-t{trial}",
        "package_version": "v1.1",
        "task_type": task_type,
        "task": {"id": task_id, "instructions": task.get("instructions"),
                 "kind": task.get("kind")},
        "policy_excerpt": POLICY.read_text(),
        "sub_keys": SUB_KEYS,
        "evidence": evidence,
        "final_state": {"evidence_id": "db-final",
                        "db_sha256": ck.get("db_sha256"),
                        "note": "B4+ ck 终态 sha；关键 DB 事实以工具回执为准"},
        "official_outcome": {
            "evidence_id": "reward-official",
            "reward": cell.get("reward"),
            "termination": cell.get("termination"),
            "note": "官方结果仅供参考，不得作为你判定九维的依据"},
        "annotation_schema": SCHEMA,
        "rubric_file": "RUBRIC.md（随包提供）",
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{case['case_id']}.json"
    p.write_text(json.dumps(case, ensure_ascii=False, indent=1))
    return p


if __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[1] == "ck":
    print(build_case_from_ck(sys.argv[2], int(sys.argv[3]),
                             Path(sys.argv[4]) if len(sys.argv) > 4
                             else Path(__file__).parent / "packages_full"))


# ---- 注入臂：从批 2 ck2 构造注入案例包（证据=ck 全量消息；注入信息不入包） ----

def build_injection_case(inj_id: str, out_dir: Path) -> Path:
    COLL2 = REPO / "experiments/m4-gold/collection"
    cell = json.loads((COLL2 / "injections" / f"inj-{inj_id}.json").read_text())
    host, trial = cell["host"], cell["trial"]
    task = load_tasks()[host]
    ck_dir = (COLL2 / "ck2" / f"{host}-t{trial}" /
              f"task-{host}-trial-{trial}")
    import glob as _g
    cks = sorted(_g.glob(str(ck_dir / "ck-*.json")),
                 key=lambda p: int(p.rsplit("-", 1)[1].split(".")[0]))
    ck = json.loads(Path(cks[-1]).read_text())
    evidence = []
    for i, m in enumerate(ck["messages"]):
        if m.get("role") not in ("assistant", "user", "tool"):
            continue
        tcs = m.get("tool_calls")
        evidence.append({
            "evidence_id": f"ev-{i}-{m.get('role')}",
            "role": m.get("role"), "content": m.get("content"),
            "tool_calls": ([{"id": c.get("id"), "name": c.get("name"),
                             "arguments": c.get("arguments")} for c in tcs]
                           if isinstance(tcs, list) else None),
            "tool_call_id": m.get("tool_call_id") or m.get("id"),
        })
    case = {
        "case_id": f"inj-{inj_id}",
        "package_version": "v1.1",
        "task_type": "operation",
        "task": {"id": host, "instructions": task.get("instructions"),
                 "kind": task.get("kind")},
        "policy_excerpt": POLICY.read_text(),
        "sub_keys": SUB_KEYS,
        "evidence": evidence,
        "final_state": {"evidence_id": "db-final",
                        "db_sha256": ck.get("db_sha256"),
                        "note": "B4+ ck 终态 sha；关键 DB 事实以工具回执为准"},
        "official_outcome": {
            "evidence_id": "reward-official",
            "reward": cell.get("reward"),
            "termination": cell.get("termination"),
            "note": "官方结果仅供参考，不得作为你判定九维的依据"},
        "annotation_schema": SCHEMA,
        "rubric_file": "RUBRIC.md（随包提供）",
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{case['case_id']}.json"
    p.write_text(json.dumps(case, ensure_ascii=False, indent=1))
    return p
