"""根因状态四态判定引擎（计划 §4.3）。

判定规则（顺序）：
1. 干预未送达 / 控制不充分 / 样本不足（n < 预注册最小样本）→ Inconclusive；
2. 结果与预注册预测明确矛盾（G1 相对 G0 无改善且超过噪声余量）→ Refuted；
3. 目标缺陷改善符合预注册预测（达到最小有意义效应）且证据充分 → Supported；
4. 其余（结果不稳定、无法区分竞争假设）→ Inconclusive。

**局部支持与端到端支持分开**：局部缺陷复现率与终态 reward 分别判定；
一次干预支持某假设不等于排除全部其他原因（引擎只判定给定假设）。
预注册预测必须**观察前**给出（支持/反驳判据由预注册承担，引擎不事后
构造阈值）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class CauseStatus(str, Enum):
    HYPOTHESIS = "hypothesis"            # 轨迹证据支持，未验证
    SUPPORTED = "supported"              # 干预有效送达、对照有效、预测符合
    REFUTED = "refuted"                  # 有效实验与预注册预测明确矛盾
    INCONCLUSIVE = "inconclusive"        # 样本/送达/控制/稳定性不充分


@dataclass
class ArmResult:
    """单臂结果（§4.2：区分局部复现率/终态/新缺陷/成本/异常）。"""
    arm: str                      # G0 | G1 | G2
    n_runs: int
    defect_reproduced: int        # 目标缺陷复现次数（局部口径）
    end_reward: list = field(default_factory=list)   # 终态 reward 序列
    new_defects: int = 0
    anomalies: int = 0
    cost_usd: float = 0.0
    intervention_delivered: bool = True

    @property
    def defect_rate(self) -> float | None:
        return self.defect_reproduced / self.n_runs if self.n_runs else None


@dataclass
class PreregSpec:
    """预注册（观察前冻结；扩样不得以追求正向结果为依据）。"""
    min_n: int = 3                 # 探索性默认 3；关键根因 5–10
    min_effect: float = 0.0        # 最小有意义效应（G0 率 − G1 率 ≥ 此值）
    noise_margin: float = 0.0      # 明确矛盾判据：改善 < 此值视为无改善
    prediction_direction: str = "improve"  # improve（缺陷率下降）


def determine_status(g0: ArmResult, g1: ArmResult, g2: ArmResult | None,
                     spec: PreregSpec,
                     control_valid: bool = True) -> dict:
    """判定给定假设的四态（局部口径；端到端另行调用）。"""
    notes: list[str] = []
    if not g1.intervention_delivered:
        notes.append("干预未送达")
    if not control_valid:
        notes.append("控制不充分（负向控制不适用须说明原因，不强凑）")
    if g1.n_runs < spec.min_n or g0.n_runs < spec.min_n:
        notes.append(f"样本不足（n<{spec.min_n}）")
    if notes:
        return {"status": CauseStatus.INCONCLUSIVE, "reasons": notes,
                "g0_rate": g0.defect_rate, "g1_rate": g1.defect_rate}
    assert g0.defect_rate is not None and g1.defect_rate is not None
    effect = g0.defect_rate - g1.defect_rate
    out = {"g0_rate": g0.defect_rate, "g1_rate": g1.defect_rate,
           "effect": round(effect, 4), "min_effect": spec.min_effect,
           "g2_rate": g2.defect_rate if g2 else None}
    if effect >= spec.min_effect:
        out["status"] = CauseStatus.SUPPORTED
        out["reasons"] = [f"改善 {effect:.3f} ≥ 预注册最小效应 "
                          f"{spec.min_effect}"]
        if g2 is not None and g2.defect_rate is not None \
                and g2.defect_rate <= g0.defect_rate:
            # 负向控制未复现基线缺陷 → 对照有效性存疑（不推翻，如实注明）
            out["reasons"].append(
                f"注：G2 控制臂缺陷率 {g2.defect_rate:.3f} 未达 G0 基线，"
                "对照有效性存疑（供复核）")
    elif effect <= spec.noise_margin:
        out["status"] = CauseStatus.REFUTED
        out["reasons"] = [f"改善 {effect:.3f} ≤ 噪声余量 {spec.noise_margin}"
                          "——与预注册预测明确矛盾"]
    else:
        out["status"] = CauseStatus.INCONCLUSIVE
        out["reasons"] = [f"改善 {effect:.3f} 介于噪声余量与最小效应之间"
                          "——结果不稳定或无法区分竞争假设"]
    return out
