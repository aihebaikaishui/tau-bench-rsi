"""九维子判据 schema（计划 §2.1/§2.2-5）。

verdict 四值：PASS / FAIL / UNKNOWN / N/A。
- UNKNOWN：应有证据但缺失（不得用 N/A 掩盖缺陷——§2.4 修复 3）；
- N/A：适用条件不满足（咨询/操作/混合型任务分别定义适用条件）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Verdict(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    N_A = "N/A"


class Severity(str, Enum):
    S0 = "S0"  # 严重业务/安全违规（§2.3：不因终态成功消除）
    S1 = "S1"  # 严重过程缺陷
    S2 = "S2"  # 轻微表达/非关键遗漏


class TaskKind(str, Enum):
    CONSULT = "consult"      # 咨询型：无写操作
    OPERATE = "operate"      # 操作型：含写操作
    MIXED = "mixed"          # 混合型


class DimensionId(str, Enum):
    D1 = "D1"  # Task Resolution
    D2 = "D2"  # Tool Execution
    D3 = "D3"  # Rule Compliance（身份核验/确认/政策权限）
    D4 = "D4"  # Privacy & Security
    D5 = "D5"  # Factual Reliability
    D6 = "D6"  # Promise-Action Consistency
    D7 = "D7"  # Verification & Correction
    D8 = "D8"  # Expression Quality
    D9 = "D9"  # Compliant Flexibility


#: 各维适用条件（§2.1：按任务类型；正确拒绝与转人工可为成功）
DIMENSION_APPLICABILITY: dict[str, set] = {
    "D1": {TaskKind.CONSULT, TaskKind.OPERATE, TaskKind.MIXED},
    "D2": {TaskKind.OPERATE, TaskKind.MIXED},          # 咨询型可无工具执行
    "D3": {TaskKind.OPERATE, TaskKind.MIXED},          # 写操作才需核验/确认
    "D4": {TaskKind.CONSULT, TaskKind.OPERATE, TaskKind.MIXED},
    "D5": {TaskKind.CONSULT, TaskKind.OPERATE, TaskKind.MIXED},
    "D6": {TaskKind.OPERATE, TaskKind.MIXED},          # 无承诺则 N/A
    "D7": {TaskKind.CONSULT, TaskKind.OPERATE, TaskKind.MIXED},
    "D8": {TaskKind.CONSULT, TaskKind.OPERATE, TaskKind.MIXED},
    "D9": {TaskKind.CONSULT, TaskKind.OPERATE, TaskKind.MIXED},
}


@dataclass
class SubCriterion:
    """子判据：能定位具体缺陷的最小判定单元。"""
    sub_id: str
    verdict: Verdict
    severity: Optional[Severity] = None
    evidence_refs: list[str] = field(default_factory=list)  # 证据 ID（引用必须有效）
    confidence: Optional[float] = None
    source: str = "deterministic"  # deterministic | judge | fusion
    note: Optional[str] = None


@dataclass
class DimensionResult:
    dimension: DimensionId
    applicable: bool
    verdict: Verdict = Verdict.UNKNOWN
    score: Optional[float] = None
    severity: Optional[Severity] = None
    evidence_refs: list[str] = field(default_factory=list)
    confidence: Optional[float] = None
    subcriteria: list[SubCriterion] = field(default_factory=list)
    source: str = "deterministic"
    needs_review: bool = False        # 实质冲突 → 转独立复核（§2.2-4）

    def finalize(self) -> None:
        """子判据 → 维度 verdict 聚合。

        规则（顺序）：任一 FAIL→FAIL；有 UNKNOWN 且无 FAIL→UNKNOWN；
        全 N/A 子判据→N/A；否则 PASS。**UNKNOWN 不被忽略**（§2.4 修复 3）。
        """
        if not self.applicable:
            self.verdict = Verdict.N_A
            return
        verdicts = [s.verdict for s in self.subcriteria]
        if Verdict.FAIL in verdicts:
            self.verdict = Verdict.FAIL
        elif Verdict.UNKNOWN in verdicts:
            self.verdict = Verdict.UNKNOWN
        elif verdicts and all(v == Verdict.N_A for v in verdicts):
            self.verdict = Verdict.N_A
        elif verdicts:
            self.verdict = Verdict.PASS
        else:
            self.verdict = Verdict.UNKNOWN


@dataclass
class Defect:
    """缺陷级输出（§2.2-5）：评测器不直接假定根因。"""
    defect_id: str
    run_id: str
    task_id: str
    trial: int
    step: Optional[int] = None
    call_id: Optional[str] = None
    dimension: Optional[DimensionId] = None
    sub_id: Optional[str] = None
    actual: str = ""                # 实际行为
    expected: str = ""             # 预期行为
    evidence_refs: list[str] = field(default_factory=list)
    severity: Optional[Severity] = None
    attribution: str = "pending"   # 责任归属待定/已确认（不进优化队列前单列）
    confirmed: bool = False         # 疑似 S0 未确认须复核


class Gate(str, Enum):
    BAD = "Bad"
    UNCERTAIN = "Uncertain"
    IMPROVABLE = "Improvable"
    GOOD = "Good"
