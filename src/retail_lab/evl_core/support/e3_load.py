"""E3 金标约束装载接口（消融 A 组：只给规范性要求，不泄违规位置）。

E3 预注册纪律：A 组=金标约束（769 单元+适用条件），**不提供违规位置**。
结构保证：本接口装载的约束对象**在类型上不含位置字段**（gold 单元里
的 location/violation_event 字段在装载时被剥离并拒绝任何注入尝试），
泄漏不可能由「忘记过滤」发生——由构造保证。

B 组=自动约束提取（走 extract_constraints），不受本接口约束。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from retail_lab.evl_core.process.constraint import Constraint, SourceType

#: 金标单元里**禁止进入 A 组装载**的字段（违规位置/答案语义——E3 不读标签）
_FORBIDDEN_FIELDS = ("violation_event", "location", "gold_defect_id",
                     "answer", "label", "annotator_votes", "violation_idx",
                     "evidence_span", "violation_text")

#: 装载后的 Constraint 亦不得携带这些键（防绕过——构造级保证）
def _assert_no_leak(c: Constraint) -> None:
    leak = [k for k in _FORBIDDEN_FIELDS
            if k in (c.spec or {}) or k in (c.applicability or {})]
    if leak:
        raise ValueError(
            f"E3 A 组装载泄漏违规位置/标签字段: {leak}（构造级拒绝）")


def load_gold_constraints(gold_path: Path) -> list[Constraint]:
    """金标约束单元 → A 组 Constraint（剥离位置/标签字段，构造级保证）。

    金标单元预期形态（冻结集）：{"unit_id", "requirement", "applicability",
    "severity", "check_target", ...}——位置/标签字段若存在即被剥离。
    """
    data = json.loads(Path(gold_path).read_text(encoding="utf-8"))
    units = data if isinstance(data, list) else data.get("units", [])
    out: list[Constraint] = []
    for u in units:
        if not isinstance(u, dict) or "requirement" not in u:
            continue
        c = Constraint(
            constraint_id=str(u.get("unit_id") or f"gold-{len(out)}"),
            requirement=str(u["requirement"]),
            source_type=SourceType.POLICY,       # 金标约束来源=规范
            source_refs=list(u.get("source_refs") or []),
            applicability=dict(u.get("applicability") or {}),
            check_target=u.get("check_target"),
            check_method=u.get("check_method", "hybrid"),
            severity=str(u.get("severity", "S2")),
            first_effective_event="task_start",
            effective_from_index=0,
            version=int(u.get("version", 1)),
            extraction_basis=["ev:0:task_start"],
            spec={"gold_unit": True},
        )
        _assert_no_leak(c)   # 构造级：剥离后仍带位置字段 → 拒绝装载
        out.append(c)
    return out


def assert_blind_package(constraints: list[Constraint]) -> None:
    """消融前批量断言：A 组包内零位置/标签字段（供 runner preflight 调用）。"""
    for c in constraints:
        _assert_no_leak(c)
