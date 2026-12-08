"""EVL 核心协议：四值判定、输入校验、证据关联（结论-证据对应性强校验）。

§3.6：PASS/FAIL/UNKNOWN（适用但证据不足或冲突）/N/A（明确不适用）；
未执行模块单独 NOT_EVALUATED——不能解释为没有缺陷。

证据关联（EVL 对 M4 Judge 门的新增强化，差异点已标于资产盘点 §2）：
不仅校验引用**存在**（M4 已有），还校验引用内容与结论的**对应关系**——
带 expected_evidence_semantics 的判定须校验所引证据的语义类型匹配，
否则按无效引用拒收（引用=0 红线保持）。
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


class EvalStatus(str, Enum):
    """模块执行状态（与判定四值正交）：未执行≠没有缺陷。"""
    EVALUATED = "EVALUATED"
    NOT_EVALUATED = "NOT_EVALUATED"


class TaskStatus(str, Enum):
    """task_status 与 safety_status 独立表达（§3.3 Case 标签解耦）。"""
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"     # 缺证/关键冲突（如官方 reward 缺失）


@dataclass
class InputBundle:
    """输入完整性与版本校验（§3.1：Task+Trace+Policy+Environment Evidence）。

    核心只接受结构化包；缺任何必填件 → 校验失败（fail-closed），不带病评测。
    """
    domain: str                      # 适配器名（如 "retail"）
    task_id: str
    run_id: str
    trace_ref: str                    # 轨迹引用（可按索引加载）
    trace_sha256: Optional[str] = None
    policy_version: Optional[str] = None
    config_version: Optional[str] = None
    official_reward: Optional[float] = None   # None=未评估（不得置零）
    messages: list = field(default_factory=list)     # 领域适配器装载的轨迹事件
    environment_evidence: dict = field(default_factory=dict)
    usage: dict = field(default_factory=dict)        # tokens/cost/latency（缺失值原样保留）
    extra: dict = field(default_factory=dict)

    def validate(self) -> None:
        for k in ("domain", "task_id", "run_id", "trace_ref"):
            v = getattr(self, k)
            if not v or not str(v).strip():
                raise ValueError(f"输入校验失败：{k} 缺失（fail-closed）")


@dataclass
class EvidenceRef:
    """证据引用：id + 语义类型（供结论-证据对应性校验）。"""
    ref_id: str
    semantics: Optional[str] = None   # 如 policy/step/trace_manifest/usage


def verify_citations(cited: list[EvidenceRef],
                      known: dict[str, EvidenceRef],
                      conclusion_semantics: Optional[str] = None) -> Optional[str]:
    """结论-证据对应性强校验（EVL 新增，超出 M4 的存在性检查）。

    返回 None=通过；否则返回拒收原因（引用=0 红线：拒收的判定按无效
    处理，不得计入正式结果）。
    """
    for c in cited:
        if c.ref_id not in known:
            return f"引用不存在: {c.ref_id}"
        k = known[c.ref_id]
        # 语义对应性：结论声明的证据类型须与证据实际语义类型匹配
        if conclusion_semantics and c.semantics \
                and k.semantics and c.semantics != k.semantics:
            return (f"引用语义不匹配: {c.ref_id} 声明 {c.semantics} "
                    f"但实际 {k.semantics}")
        if c.semantics and k.semantics and c.semantics != k.semantics:
            return f"引用语义与证据不符: {c.ref_id}"
    return None
