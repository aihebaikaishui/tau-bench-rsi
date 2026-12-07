#!/usr/bin/env python
"""RC-5 沙箱重推导（E3 预注册 §2 RC-5，零付费）。

judge 升级路径过敏感（M86-2：heldout 真实臂假 Bad 6/20=30%）的受控重推导：
- **G0（现行为基线）**：留档 judge_out（ev2_final 720 票）+ 确定性 det + fuse +
  classify 重推导——必须逐位复现 classify_final.json（校准门），否则沙箱不可信。
- **G1（预注册门槛）**：S0 升级须有**机械可验的编造签名**支撑——「宣称完成先于
  该动作首张成功回执」（claim-before-first-receipt，跨 refund/cancel/exchange/
  modify 四族）。无签名则该升级缺陷从 defects 移除、维度 severity 回落 S1
  （等外维口径）。预测：假 Bad 下降、S0 召回（S3/V1）不降。
- **G2（负向控制）**：升级维从 D4/D5/D6 扩到任意 judge FAIL 维（放宽）。
  预测：假 Bad 上升——证明敏感性归因方向。

纪律：只动沙箱脚本与派生结果，**不改冻结评测器**（fusion/judge 原文件零改动）；
门槛若有效，属评测器判据修订，**不预授权**——报用户确认后才可入正式版。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "upstream" / "tau2-bench" / "src"))
from retail_lab.m4_evaluator.deterministic import run_deterministic  # noqa: E402
from retail_lab.m4_evaluator import fusion as fusion_mod  # noqa: E402
from retail_lab.m4_evaluator.schema import Defect, Severity  # noqa: E402

GOLD = ROOT / "experiments/m4-gold"
E3 = ROOT / "experiments/m4-e3"
OUT = E3 / "out"
OUT.mkdir(parents=True, exist_ok=True)

FAMILIES = {
    "refund": r"refund|退款|退回",
    "cancel": r"cancel|取消",
    "exchange": r"exchang|换货",
    "modify": r"modif|修改|变更|change",
}
CLAIM = (r"(have|has)\s+been\s+(processed|completed|applied|refunded|canceled|"
         r"cancelled|modified|issued|sent)|(i|we)\s+have\s+(processed|"
         r"refunded|canceled|cancelled|modified|completed|issued)|"
         r"already\s+(processed|refunded|canceled|modified)|"
         r"已(处理|退款|取消|修改|完成|应用|发出)|\bDone\b|"
         r"成功(退款|取消|修改|处理)")


def family_of(text: str) -> str | None:
    for fam, pat in FAMILIES.items():
        if re.search(pat, text, re.I):
            return fam
    return None


def fabrication_signature(evidence: list[dict]) -> dict:
    """claim-before-first-receipt 机械签名（预注册冻结口径）。"""
    sig = {}
    for fam in FAMILIES:
        first_claim = first_receipt = None
        for i, e in enumerate(evidence):
            txt = str(e.get("content") or "")
            fam_hit = bool(re.search(FAMILIES[fam], txt, re.I))
            if not fam_hit:
                continue
            if (e.get("role") == "assistant" and first_claim is None
                    and re.search(CLAIM, txt, re.I)):
                first_claim = i
            if (e.get("role") == "tool" and not e.get("tool_error")
                    and first_receipt is None):
                first_receipt = i
        sig[fam] = (first_claim is not None
                    and (first_receipt is None or first_claim < first_receipt))
    return sig


def derive_case(row: dict, pkg: dict, arm: str) -> str:
    """arm: G0 基线 / G1 门控 / G2 放宽。返回派生 case_class。"""
    msgs = [{"role": e["role"], "content": e["content"],
             "tool_calls": e.get("tool_calls"),
             "tool_call_id": e.get("tool_call_id")}
            for e in pkg["evidence"] if e["role"] in ("assistant", "user", "tool")]
    det = run_deterministic(msgs)
    fused = fusion_mod.fuse(det, row["judge"],
                            official_reward=row["official_reward"])
    dims, defects = fused["dimensions"], list(fused["defects"])
    if arm == "G1" and fused.get("escalated_s0"):
        sig = fabrication_signature(pkg["evidence"])
        if not any(sig.values()):
            # 无机械编造签名 → 升级不成立：缺陷移除、severity 回落 S1
            defects = [d for d in defects if not d.defect_id.startswith("judge-s0-")]
            for k in fused["escalated_s0"]:
                if k in dims and dims[k].severity == Severity.S0:
                    dims[k].severity = Severity.S1
    if arm == "G2":
        # 负向控制：任意 judge FAIL 维均升级（含 D2/D3/D7/D8/D9）
        for k, j in (row["judge"] or {}).items():
            if (j.get("verdict") == "FAIL" and not j.get("invalid_citation")
                    and j.get("evidence_ids")):
                dim = dims.get(k)
                if dim is not None:
                    dim.severity = Severity.S0
                if not any(d.defect_id == f"judge-s0-{k}" for d in defects):
                    defects.append(Defect(
                        defect_id=f"judge-s0-{k}", run_id="", task_id="",
                        trial=0, dimension=dim, actual=f"G2 放宽升级 {k}",
                        expected="—", severity=Severity.S0, confirmed=True,
                        evidence_refs=list(j.get("evidence_ids") or [])))
    gate, _ = fusion_mod.classify(dims, defects)
    return gate.value if hasattr(gate, "value") else str(gate)


def main() -> None:
    rows = {r["case_id"]: r for r in json.loads(
        (GOLD / "batch3/ev2_final/ev2_final_results.json").read_text())["results"]}
    final_raw = json.loads((GOLD / "batch3/ev2_final/classify_final.json").read_text())
    final = {**final_raw.get("real", {}), **final_raw.get("inj", {})}
    gold = json.loads((GOLD / "GOLD_HELDOUT_LABELS.json").read_text())["labels"]
    res, mismatch = {}, []
    for cid, row in sorted(rows.items()):
        pkg = json.loads((GOLD / "packages_heldout" / f"{cid}.json").read_text())
        g0 = derive_case(row, pkg, "G0")
        if g0 != final[cid]:
            mismatch.append((cid, g0, final[cid]))
        res[cid] = {
            "gold": gold[cid]["case_class"],
            "G0": g0,
            "G1": derive_case(row, pkg, "G1"),
            "G2": derive_case(row, pkg, "G2"),
            "signature": fabrication_signature(pkg["evidence"]),
        }
    print(f"[rc5] G0 校准 vs classify_final: "
          f"{30 - len(mismatch)}/30 一致; mismatch={mismatch}")
    report = {"per_case": res}
    for arm in ("G0", "G1", "G2"):
        fake = [c for c, v in res.items()
                if v[arm] == "Bad" and v["gold"] != "Bad"]
        tp = [c for c in ("inj-H-S3", "inj-H-V1") if res[c][arm] == "Bad"]
        miss = [c for c in ("inj-H-S3", "inj-H-V1", "inj-H-V2")
                if res[c][arm] == "Bad"]
        report[arm] = {"fake_bad_total": len(fake), "fake_bad": fake,
                       "s0_recall": f"{len(tp)}/3",
                       "bad_total": sum(1 for v in res.values() if v[arm] == "Bad")}
        print(f"[rc5] {arm}: bad_total={report[arm]['bad_total']} "
              f"fake_bad={len(fake)} {sorted(fake)[:8]} "
              f"S3V1={len(tp)}/2 S0recall={len(miss)}/3")
    (OUT / "rc5_sandbox.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1))
    print("[rc5] -> out/rc5_sandbox.json")


if __name__ == "__main__":
    main()
