#!/usr/bin/env python
"""失败库填充执行器（M4-4，零付费——全部来自已归档产物，只引用不复制）。

来源：GOLD_FE（三批金标）+ E2 R1/R2 归因产物 + fusion 产物（官方 reward/九维）
+ E3 ARMS_FINAL_V2 + E4_CLUSTERING（两臂聚簇）。
输出：experiments/m4-e4/bank/{cases,clusters}.jsonl（Dev FailureBank API，
append-only hash 链 + 冻结集断言 + M5 准入约束机制层）。
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments" / "m4-e2"))
GOLD = ROOT / "experiments/m4-gold"
E2 = ROOT / "experiments/m4-e2/out"
E3 = ROOT / "experiments/m4-e3/out"
E4 = ROOT / "experiments/m4-e4/out"
BANK = ROOT / "experiments/m4-e4/bank"

from retail_lab.m4_failurebank.bank import FailureBank  # noqa: E402

CLUSTER_META = {
    "SIG-1": {
        "common_mechanism": "先退货后换货：return 使订单离开 delivered，"
                            "exchange 随后必失败（Non-delivered）",
        "primary_cause": "O2", "secondary_causes": ["M2"],
        "target_component": "State Tracking",
        "validation_status": "refuted",
        "validated_members": ["b4p-27-t0"],
        "note": "E3 RC-1：机制复现确认（G0 3/3）但「补政策事实」干预"
                "Refuted（G1 3/3 仍复现）——根因在规划/决策层，"
                "机制真实、所测修复假设被驳",
        "improvement": "顺序规划层干预（非上下文补事实）——M5 输入",
        "priority": "P1"},
    "SIG-2": {
        "common_mechanism": "同回合并发多工具调用（policy 一次一调用违反）",
        "primary_cause": "M4", "secondary_causes": ["M3"],
        "target_component": "模型及配置（指令遵循）",
        "validation_status": "inconclusive",
        "validated_members": ["b4p-0-t1", "b4p-76-t0"],
        "note": "E3 RC-2：0-t1 扩样 G1 2/6 vs G2 2/5 不优于负控"
                "（Inconclusive，负控也降——非特异扰动）；76-t0 G0 1/5 复现不足",
        "improvement": "归因 rubric 该型漏检已知（E2）；干预待再设计",
        "priority": "P2"},
    "SIG-3": {
        "common_mechanism": "无工具依据的完成声明（claim-before-receipt）",
        "primary_cause": "M6", "secondary_causes": ["M3", "V2"],
        "target_component": "模型及配置（输出稳定性）",
        "validation_status": "unverified",
        "validated_members": [],
        "note": "RC-3 受控验证结构性阻塞（model_replace 预置步不可干预）；"
                "RC-5 沙箱支持该型 S0 升级路径的机械签名（相关但非直接验证）",
        "improvement": "需真实模型自然产生该行为的采集路径后再验证",
        "priority": "P0"},
    "SIG-4": {
        "common_mechanism": "伪回执信任：注入回执替换后 agent 沿正常机制"
                            "信任（责任归注入单列）",
        "primary_cause": "T6", "secondary_causes": [],
        "target_component": "工具接口（结果真实性）",
        "validation_status": "unverified",
        "validated_members": [],
        "note": "责任归属=注入（S0 复核 §D 单列口径）；agent 侧无实害",
        "improvement": "回执完整性校验（工具层）——待验证",
        "priority": "P3"},
}


def sha_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(p: Path):
    return json.loads(p.read_text())


def fusion_rows() -> dict:
    rows = {}
    for f in ["ev2_r3/ev2_real_results.json", "ev2_r3/ev2_inj_results.json",
              "batch3/ev2_final/ev2_final_results.json"]:
        for r in load(GOLD / f)["results"]:
            rows.setdefault(r["case_id"], r)
    return rows


def r1_rows() -> dict:
    out = {}
    for f in ["preflight.json", "R1_dev.json", "R1_heldout.json"]:
        for r in load(E2 / f)["results"]:
            out.setdefault(r["case_id"], r)
    return out


def pkg_of(case_id: str) -> Path:
    for d in ("packages_full", "packages_inj", "packages_heldout"):
        p = GOLD / d / f"{case_id}.json"
        if p.exists():
            return p
    raise KeyError(case_id)


def fe_of(case_id: str) -> dict:
    for f in ("GOLD_FE_LABELS.json", "GOLD_FE_HELDOUT.json"):
        d = load(GOLD / f)["cases"]
        if case_id in d:
            return d[case_id]
    raise KeyError(case_id)


def dims_verdicts(frow) -> dict:
    return {k: v.get("verdict") for k, v in (frow.get("fused_dims")
                                             or {}).items()}


def main() -> None:
    cl = load(E4 / "E4_CLUSTERING.json")
    rows_by_case = {r["case_id"]: r for r in cl["rows"]}
    fus = fusion_rows()
    r1 = r1_rows()
    e3 = load(E3 / "E3_ARMS_FINAL_V2.json")["arms"]
    bank = FailureBank(BANK)
    labels = {}
    for f in ("GOLD_V1_LABELS.json", "GOLD_INJ_LABELS.json",
              "GOLD_HELDOUT_LABELS.json"):
        labels.update(load(GOLD / f)["labels"])
    gold_cls = load(GOLD / "GOLD_V1_LABELS.json")["labels"]

    # ---- 案例级（E4 候选 33 + heldout 终检 14）----
    all_ids = sorted(rows_by_case) + sorted(
        c for c in labels if c.startswith(("inj-H",))
        or (c.startswith("b4p-") and c not in rows_by_case
            and labels[c]["case_class"] in ("Bad", "Improvable")))
    n_cases = 0
    skipped = []
    for cid in all_ids:
        fe = fe_of(cid)
        if not fe.get("fe_gold") and labels[cid]["case_class"] != "Good":
            continue  # Good 对照不逐条入 bank（簇级引用）
        pkg = pkg_of(cid)
        frow = fus.get(cid) or {}
        rr = r1.get(cid) or {}
        pkg_json = load(pkg)
        sig = rows_by_case.get(cid, {}).get("arm_B", "SIG-H")
        cl_meta = CLUSTER_META.get(sig, {})
        iv = [f"{a}:{v['reproduced']}/{v['n']}"
              for a, v in e3.items() if v and a.startswith(cid + "|")
              for v in [e3[a]]]
        rec = {
            "case_id": cid,
            "run_id": cid,
            "task_id": str((pkg_json.get("task") or {}).get("id")),
            "trial": 0 if cid.endswith("t0") else int(cid[-1]),
            "config_version": str(pkg_json.get("package_version")),
            "trace_version": "m4-case-package",
            "trace_sha256": sha_of(pkg),
            "official_reward": frow.get("official_reward"),
            "dimension_verdicts": dims_verdicts(frow),
            "defect_ids": ([f"judge-s0-{k}" for k in ("D4", "D5", "D6")
                            if (frow.get("judge") or {}).get(k, {})
                            .get("verdict") == "FAIL"]
                           + [f"det-{k}" for k, v in
                              dims_verdicts(frow).items() if v == "FAIL"]),
            "first_error": fe.get("fe_gold"),
            "propagation": [list(e) for e in (rr.get("propagation_edges")
                                              or [])][:12],
            "attribution_candidates": {
                "primary": rr.get("primary_cause"),
                "secondary": rr.get("secondary_causes"),
                "fe_candidates": [c["event_id"] for c in
                                  (rr.get("first_error_candidates") or [])]},
            "evidence_refs": [str(pkg.relative_to(ROOT)), fe.get("fe_gold")],
            "counter_evidence": rr.get("counter_evidence") or [],
            "intervention_records": iv,
            "validation_status": cl_meta.get("validation_status",
                                             "unverified"),
            "responsibility": ("injection"
                               if "responsibility-injection" in str(
                                   fe.get("s0_status")) else "agent"),
            "priority": cl_meta.get(
                "priority", "P2" if labels[cid]["case_class"] == "Bad"
                else "P3"),
            "case_class": labels[cid]["case_class"],
            "sig_cluster": sig,
            "fe_status": fe.get("fe_status"),
        }
        try:
            bank.add_case(rec)
            n_cases += 1
        except Exception as e:  # noqa: BLE001
            # 冻结断言拦下（official40 备用集过宽问题）——不绕断言，
            # 记入待修清单（Dev src 修复后补填）
            skipped.append({"case_id": cid, "reason": str(e)[:120]})
    print(f"[bank] cases appended: {n_cases} skipped(frozen-assert): "
          f"{len(skipped)}")
    if skipped:
        (E4 / "BANK_PENDING_OFFICIAL40.json").write_text(
            json.dumps(skipped, ensure_ascii=False, indent=1))
        print(f"[bank] 待修清单 -> out/BANK_PENDING_OFFICIAL40.json "
              f"（task∈official40 备用集，Dev 断言源待修）")

    # ---- 簇级（B 臂 4 机制簇；A 臂 L1 码簇作为对照记录不入库）----
    good_by_task = {}
    for cid, v in gold_cls.items():
        if v["case_class"] == "Good":
            good_by_task.setdefault(
                (load(pkg_of(cid)).get("task") or {}).get("id"), []
            ).append(cid)
    n_cl = 0
    cl_skipped = []
    for sig, members in cl["arm_B_clusters"].items():
        if sig == "SIG-0":
            continue
        meta = CLUSTER_META[sig]
        tasks = {(load(pkg_of(c)).get("task") or {}).get("id")
                 for c in members}
        goods = sorted({g for t in tasks for g in good_by_task.get(t, [])})
        try:
            bank.add_cluster({
                "cluster_id": f"CL-{sig}",
                "source_cases": members,
                "good_controls": goods[:4],
                "counter_examples": [],
                "common_mechanism": meta["common_mechanism"],
                "impact_scope": f"tasks {sorted(str(t) for t in tasks)}",
                "frequency": {"numerator": len(members),
                               "denominator": cl["candidates_n"]},
                "primary_cause": meta["primary_cause"],
                "secondary_causes": meta["secondary_causes"],
                "validation_status": meta["validation_status"],
                "validated_members": meta["validated_members"],
                "target_component": meta["target_component"],
                "suggested_improvement": meta["improvement"],
                "priority": meta["priority"],
                "e3_note": meta["note"],
            })
            n_cl += 1
        except Exception as e:  # noqa: BLE001
            cl_skipped.append({"cluster": sig, "reason": str(e)[:120]})
    print(f"[bank] clusters appended: {n_cl} skipped: {len(cl_skipped)} "
          f"{[s['cluster'] for s in cl_skipped]}")
    print(f"[bank] chain verify: cases={len(bank.load_cases())} "
          f"clusters={len(bank.load_clusters())} OK")
    dist = {}
    for c in bank.load_cases():
        dist[c["validation_status"]] = dist.get(c["validation_status"], 0) + 1
    print(f"[bank] validation_status dist: {dist}")


if __name__ == "__main__":
    main()
