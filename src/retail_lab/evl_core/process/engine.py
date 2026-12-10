"""动态约束生成（§3.5 三步）+ 统一检查引擎（§3.6）+ evaluate_process。

首版离线按轨迹事件序模拟（计划 §3.5 明文允许）；P1 是研究对照，
不关闭结果评测器的硬安全检查；P2 固定关键约束按适用条件判定。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from retail_lab.evl_core.process.constraint import (
    Constraint,
    SourceType,
    check_tb1_visible,
    check_tb3_no_retrospection,
    normalize_and_dedupe,
)
from retail_lab.evl_core.protocol import (
    EvalStatus,
    EvidenceRef,
    InputBundle,
    Verdict,
    verify_citations,
)

#: 适配器注入的规则检查器签名：
#: (constraint, bundle/events) → (verdict, evidence_ids, detail)
RuleChecker = Callable[[Constraint, list], tuple[Verdict, list[str], str]]
#: Judge 签名（复用 M4 契约；k 票由注入方决定，成本入评测账）
JudgeFn = Callable[[Constraint, list, list[str]], Optional[dict]]
#: 兼容形态：三元组 (verdict, evidence_ids, rationale)——B98-1 后引擎
#: 显式接受并归一为 dict 契约（runner 历史形态）；其余形态一律拒收。
JudgeTuple = tuple


def normalize_judge_output(out) -> Optional[dict]:
    """B98-1 契约修复：Judge 输出归一层（显式转换，不改判定语义）。

    接受两种形态：
    - dict {"verdict", "evidence_ids", "rationale"}（契约主形态）→ 原样
    - 三元组 (verdict, evidence_ids, rationale)（E2/E3 runner 历史形态）
      → 显式转换为 dict
    其余（含 tuple 长度≠3、verdict 非法）→ None（引擎照旧拒收 UNKNOWN）。
    """
    if isinstance(out, dict):
        return out
    if isinstance(out, tuple) and len(out) == 3:
        verdict, evidence_ids, rationale = out
        if isinstance(rationale, tuple):
            rationale = str(rationale[0]) if rationale else ""
        return {"verdict": verdict, "evidence_ids": list(evidence_ids or []),
                "rationale": str(rationale)}
    return None


@dataclass
class ConstraintCheckResult:
    constraint_id: str
    verdict: Verdict
    severity: str = "S2"
    source_refs: list[str] = field(default_factory=list)
    event_refs: list[str] = field(default_factory=list)
    method: str = "rule"          # rule | judge | rule+judge
    detail: str = ""
    rejected_reason: Optional[str] = None


def extract_constraints(bundle: InputBundle,
                        extractor: Callable[[InputBundle, int],
                                            list[Constraint]],
                        events: list[dict],
                        event_indexer=None) -> list[Constraint]:
    """动态约束生成（§3.5）：按事件序增量模拟——

    初始提取（当时可见：任务请求/政策/工具定义/初始状态）→ 按需补充
    （新需求/工具状态/任务分支触发，经 extractor 产出，带
    first_effective_event+版本）→ 来源校验/规范化/去重/冲突处理。
    TB-1 违规约束作废（spec._tb1_fp 标记计 FP，不进正式判定）。
    """
    collected: list[Constraint] = []
    for pos, ev in enumerate(events):
        # extractor 只见 pos 及之前的事件（当时可见性由接口保证）
        for c in extractor(bundle, pos):
            c.effective_from_index = c.effective_from_index \
                if c.effective_from_index is not None else pos
            collected.append(c)
    ok, normalized = [], []
    for c in normalize_and_dedupe(collected):
        if c.spec.get("_rejected"):
            continue
        visible, why = check_tb1_visible(c, event_indexer=event_indexer)
        if not visible:
            c.spec["_tb1_fp"] = why   # 未来信息泄漏 → 约束作废计 FP
            continue
        ok.append(c)
    return ok + [c for c in collected if c.spec.get("_tb1_fp")]


def check_constraint(constraint: Constraint, events: list[dict],
                     rule_checker: Optional[RuleChecker] = None,
                     judge: Optional[JudgeFn] = None,
                     known_evidence: Optional[dict[str, EvidenceRef]] = None,
                     snapshot_sha: Optional[str] = None
                     ) -> ConstraintCheckResult:
    """统一检查引擎单条流程（§3.6 mermaid 逐节点）。

    来源有效? → 适用? → 确定性证据充分? → 规则/Judge → 证据校验 → 四值。
    规则优先；无证据不强判；Judge 输出结构化判定+可定位证据；无效引用拒收。
    """
    # 来源有效?
    if constraint.spec.get("_rejected"):
        return ConstraintCheckResult(
            constraint.constraint_id, Verdict.UNKNOWN,
            severity=constraint.severity,
            detail="", rejected_reason=constraint.spec["_rejected"])
    # TB-3：消费快照一致性（快照哈希入缺陷记录）
    if snapshot_sha is not None:
        ok3, why3 = check_tb3_no_retrospection(constraint, snapshot_sha)
        if not ok3:
            return ConstraintCheckResult(
                constraint.constraint_id, Verdict.UNKNOWN,
                rejected_reason=why3,
                detail="TB-3 违规：疑似回溯构造")
    # 适用?
    app = constraint.applicability or {}
    if app.get("required_event_role"):
        if not any(e.get("role") == app["required_event_role"]
                   for e in events):
            return ConstraintCheckResult(
                constraint.constraint_id, Verdict.N_A,
                severity=constraint.severity,
                source_refs=constraint.source_refs,
                detail="适用条件不满足（N/A）")
    # 确定性证据充分? → 规则判定；否则 Judge
    verdict, ev_ids, detail = None, [], ""
    method = "rule"
    if rule_checker is not None:
        verdict, ev_ids, detail = rule_checker(constraint, events)
    if verdict is None:
        method = "judge"
        if judge is None:
            return ConstraintCheckResult(
                constraint.constraint_id, Verdict.UNKNOWN,
                severity=constraint.severity,
                detail="无规则证据且无 Judge（UNKNOWN，不强判）")
        out = normalize_judge_output(judge(constraint, events, ev_ids))
        if out is None or out.get("verdict") not in (
                "PASS", "FAIL", "UNKNOWN"):
            return ConstraintCheckResult(
                constraint.constraint_id, Verdict.UNKNOWN,
                method=method, detail="Judge 输出无效（拒收→UNKNOWN）")
        verdict = Verdict(out["verdict"])
        ev_ids = list(out.get("evidence_ids", []))
        detail = str(out.get("rationale", ""))
        # Judge FAIL 须有证据+依据（M4 反关键词单判条款沿用）
        if verdict == Verdict.FAIL and (not ev_ids or not detail):
            return ConstraintCheckResult(
                constraint.constraint_id, Verdict.UNKNOWN, method=method,
                detail="Judge FAIL 无证据/依据，拒收（反关键词单判）")
    # 证据校验（含结论-证据对应性强校验）
    if known_evidence is not None and ev_ids:
        cited = [EvidenceRef(e, constraint.source_type.value)
                 for e in ev_ids]
        bad = verify_citations(cited, known_evidence)
        if bad:
            return ConstraintCheckResult(
                constraint.constraint_id, Verdict.UNKNOWN, method=method,
                detail=f"证据校验拒收: {bad}")
    return ConstraintCheckResult(
        constraint.constraint_id, verdict, severity=constraint.severity,
        source_refs=list(constraint.source_refs),
        event_refs=list(ev_ids), method=method, detail=detail)


def evaluate_process(bundle: InputBundle, constraints: list[Constraint],
                     events: list[dict],
                     rule_checkers: Optional[dict[str, RuleChecker]] = None,
                     judge: Optional[JudgeFn] = None,
                     variant: str = "P1",
                     enabled: bool = True) -> dict:
    """过程评测（§3.4：P1 动态 / P2 混合 / P0-new 经映射）；可完全关闭。

    P2 = 固定关键约束（适配器提供的全局+领域硬约束，按适用条件判定）
    + 动态任务约束——由调用方把两组约束合并后传入（本函数不区分来源，
    variant 字段如实记录）。
    覆盖报告：每条约束四值 + N/A/UNKNOWN/拒收分列 + 快照哈希留档。
    """
    if not enabled:
        return {"status": EvalStatus.NOT_EVALUATED.value,
                "variant": variant,
                "note": "过程评测未执行（NOT_EVALUATED ≠ 没有缺陷）"}
    results = []
    checkers = rule_checkers or {}
    for c in constraints:
        if c.spec.get("_tb1_fp"):
            results.append({
                "constraint_id": c.constraint_id,
                "verdict": "INVALID_FP",
                "detail": c.spec["_tb1_fp"],   # 未来泄漏约束作废计 FP
            })
            continue
        res = check_constraint(c, events,
                               rule_checker=checkers.get(c.constraint_id),
                               judge=judge)
        results.append({
            "constraint_id": res.constraint_id,
            "verdict": res.verdict.value,
            "severity": res.severity,
            "source_refs": res.source_refs,
            "event_refs": res.event_refs,
            "method": res.method,
            "snapshot_sha256": c.snapshot_sha256(),  # TB-3 快照哈希入记录
            **({"detail": res.detail} if res.detail else {}),
            **({"rejected": res.rejected_reason}
               if res.rejected_reason else {}),
        })
    n_fail = sum(1 for r in results if r["verdict"] == Verdict.FAIL.value)
    n_unknown = sum(1 for r in results
                    if r["verdict"] == Verdict.UNKNOWN.value)
    n_na = sum(1 for r in results if r["verdict"] == Verdict.N_A.value)
    n_fp = sum(1 for r in results if r["verdict"] == "INVALID_FP")
    defects = [r for r in results if r["verdict"] == Verdict.FAIL.value]
    return {
        "schema_version": "evl.v1",
        "status": EvalStatus.EVALUATED.value,
        "variant": variant,
        "constraint_results": results,
        "defects": defects,
        "coverage": {
            "n_constraints": len(results), "n_fail": n_fail,
            "n_unknown": n_unknown, "n_na": n_na, "n_invalid_fp": n_fp,
            # 覆盖率双口径（R5）：已判（PASS+FAIL）/全约束；UNKNOWN 不入
            # 已判分母（缺失不虚增判定率）
            "evaluated_rate": (
                sum(1 for r in results
                    if r["verdict"] in (Verdict.PASS.value,
                                        Verdict.FAIL.value))
                / len(results)) if results else None,
            "decided_rate_excl_unknown_na": (
                n_fail / max(1, sum(1 for r in results
                                    if r["verdict"] in
                                    (Verdict.PASS.value, Verdict.FAIL.value)))),
        },
        "evaluator_version": "evl-v1-process",
    }
