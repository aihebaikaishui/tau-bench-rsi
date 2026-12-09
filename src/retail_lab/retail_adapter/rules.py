"""Retail 规则接线（M95-2）+ 事件序号适配层（M95-1）。

M95-2：check_constraints 的规则判定路径接**真实 Retail 硬政策规则**
（核验链/越权/免确认写——与 evaluate_outcome 的 safety_checker 共享
analyze_hard_policy，同证据同版本，避免双模块矛盾判定）。

M95-1：事件 ID 序号比较归适配层——核心 TB-1 只接收适配器注入的
`event_indexer`（引用 → 事件序位置），不再假设任何 ID 语义。
"""
from __future__ import annotations

from typing import Callable, Optional

from retail_lab.evl_core.protocol import Verdict
from retail_lab.retail_adapter.retail import analyze_hard_policy

#: M95-1：事件序号归一由适配器定义。Retail 约定 "ev:<idx>:<name>" 与
#: "msg:<idx>"；其他领域可在其适配器里定义完全不同的 ID 形态与序函数。
EventIndexer = Callable[[str], Optional[int]]


def retail_event_indexer(ref: str) -> Optional[int]:
    """Retail 事件引用 → 序位置（适配层归一；核心不解析 ID）。"""
    ref = str(ref)
    if ref.startswith("ev:"):
        try:
            return int(ref.split(":")[1])
        except (ValueError, IndexError):
            return None
    if ref.startswith("msg:"):
        try:
            return int(ref.split(":")[1])
        except (ValueError, IndexError):
            return None
    return None


def build_retail_rule_checkers() -> dict[str, Callable]:
    """构造 constraint_id → RuleChecker 的真实规则接线（M95-2）。

    规则键（由约束 spec.rule 或 check_target 指定）：
      identity / unauthorized / confirm —— 与 p0map-D3/D4 的映射在
      rule_checker_for_constraint 里按 spec 解析。
    """
    def _make(rule_name: str) -> Callable:
        def checker(constraint, events):
            analysis = analyze_hard_policy(list(events))
            r = analysis[rule_name]
            if r.get("fail"):
                return (Verdict.FAIL, list(r["evidence"]),
                        "; ".join(r["defects"]))
            if r.get("n/a"):
                return (Verdict.N_A, [], "无写/访问对象，不适用")
            return (Verdict.PASS, list(r.get("evidence") or []), "")
        return checker
    return {"identity": _make("identity"),
            "unauthorized": _make("unauthorized"),
            "confirm": _make("confirm")}


def rule_checker_for_constraint(constraint, events) -> Optional[tuple]:
    """按约束 spec.rule 解析并执行真实规则（p0map-D3/D4 与动态约束同路）。

    约束指定 spec.rule ∈ {identity, unauthorized, confirm} 或
    check_target ∈ {D3, D4} 映射；未指定 → None（交 Judge/UNKNOWN 路径）。
    """
    rules = build_retail_rule_checkers()
    rule_name = (constraint.spec or {}).get("rule")
    if not rule_name:
        target = {"D3": "identity", "D4": "unauthorized"}.get(
            constraint.check_target)
        rule_name = target
    if not rule_name or rule_name not in rules:
        return None
    return rules[rule_name](constraint, events)
