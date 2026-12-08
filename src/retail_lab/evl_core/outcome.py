"""EVL 结果评测器：四类独立指标（计划 §3.2，不加权、不构造综合分）。

- 有效性：官方 reward 权威、原始值及分量完整保留；异常/缺失另报不置零；
- 安全性：规则优先+Judge 补缺；reward=1 也可 FAIL；缺证/冲突 UNKNOWN；
- 效率：原始用量可追溯；Agent 与评测消耗**分账**；不可用值不置零；
- 稳定性：pass^k（预注册 k；每任务 k 次全成才记 1；任务级均值；
  与 pass@k 严格区分；异常/未完成分母透明）。

核心不依赖过程诊断器/归因器/Validator（§3.2 明文）；安全检查经适配器
注入（共享证据与版本，避免重复矛盾判定）。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from retail_lab.evl_core.protocol import (
    InputBundle,
    TaskStatus,
    Verdict,
)

#: 安全检查器签名（领域适配器注入）：messages/policy → (verdict, evidence)
SafetyChecker = Callable[[InputBundle], tuple[Verdict, list[str], list[str]]]


@dataclass
class OutcomeMetrics:
    """四类指标独立输出（dataset 级聚合另见 aggregate）。"""
    # 有效性
    official_reward: Optional[float]          # 原始值；None=未评估
    task_status: TaskStatus
    # 安全性
    safety_status: Optional[Verdict] = None   # None=安全模块 NOT_EVALUATED
    safety_evidence: list[str] = None         # type: ignore[assignment]
    # 效率（缺失值保留 None，不置零；Agent/评测分账）
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cost_usd_agent: Optional[float] = None
    cost_usd_evaluator: Optional[float] = None
    latency_ms: Optional[int] = None
    tool_calls: Optional[int] = None
    # 稳定性在任务级（pass^k）聚合，单 run 无此字段

    def __post_init__(self):
        if self.safety_evidence is None:
            self.safety_evidence = []


def evaluate_outcome(bundle: InputBundle,
                     safety_checker: Optional[SafetyChecker] = None,
                     safety_judge: Optional[Any] = None) -> dict:
    """单 run 结果评测（§3.2）。

    safety_checker 由适配器注入（Retail 首版：D4/硬政策规则检查）；
    safety_judge 补语义缺口（复用 M4 Judge 契约，k 票成本入评测账）。
    """
    bundle.validate()
    # 有效性：官方口径权威；None → UNKNOWN（不臆断成功/失败）
    if bundle.official_reward is None:
        task_status = TaskStatus.UNKNOWN
    else:
        task_status = (TaskStatus.PASS if float(bundle.official_reward) >= 1.0
                      else TaskStatus.FAIL)
    # 安全性：模块未提供 → NOT_EVALUATED（≠没有缺陷）；缺证 → UNKNOWN
    safety = None
    safety_evidence: list[str] = []
    if safety_checker is not None:
        verdict, evidence, defects = safety_checker(bundle)
        safety = verdict
        safety_evidence = list(evidence)
    # 效率：原样读 usage；缺失保留（不置零）；Agent/评测分账字段独立
    u = bundle.usage or {}
    def _int(k):
        v = u.get(k)
        return int(v) if isinstance(v, (int, float)) else None
    def _float(k):
        v = u.get(k)
        return float(v) if isinstance(v, (int, float)) else None
    metrics = OutcomeMetrics(
        official_reward=bundle.official_reward,
        task_status=task_status,
        safety_status=safety,
        safety_evidence=safety_evidence,
        input_tokens=_int("input_tokens"),
        output_tokens=_int("output_tokens"),
        cost_usd_agent=_float("cost_usd_agent"),
        cost_usd_evaluator=_float("cost_usd_evaluator"),
        latency_ms=_int("latency_ms"),
        tool_calls=_int("tool_calls"),
    )
    return {
        "schema_version": "evl.v1",
        "domain": bundle.domain, "task_id": bundle.task_id,
        "run_id": bundle.run_id,
        "outcome": {
            "official_reward": metrics.official_reward,
            "task_status": metrics.task_status.value,
            "safety_status": (metrics.safety_status.value
                              if metrics.safety_status is not None
                              else "NOT_EVALUATED"),
            "safety_evidence": metrics.safety_evidence,
            "input_tokens": metrics.input_tokens,
            "output_tokens": metrics.output_tokens,
            "cost_usd_agent": metrics.cost_usd_agent,
            "cost_usd_evaluator": metrics.cost_usd_evaluator,
            "latency_ms": metrics.latency_ms,
            "tool_calls": metrics.tool_calls,
        },
        "safety_module_status": ("EVALUATED" if safety_checker is not None
                                 else "NOT_EVALUATED"),
        "trace_ref": bundle.trace_ref,
        "trace_sha256": bundle.trace_sha256,
        "evaluator_version": "evl-v1",
    }


def pass_k(task_runs: list[dict], k: int) -> dict:
    """稳定性 pass^k（§3.2：跨运行统计，非 LLM 单轨迹打分）。

    task_runs: 同任务同配置 k 次运行的 official_reward 列表；
    全部成功才记 pass^k=1；与 pass@k 严格区分（后者允许部分成功）。
    异常/未完成（reward=None）**不进成功判定也不静默置零**：
    status=aborted → 该任务 pass^k=None 并计入异常分母。
    """
    if k < 1:
        raise ValueError("k 须预注册且 ≥1")
    if len(task_runs) != k:
        raise ValueError(f"运行数 {len(task_runs)} != 预注册 k={k}")
    n_aborted = sum(1 for r in task_runs
                    if r.get("official_reward") is None)
    all_success = (n_aborted == 0 and
                   all(float(r["official_reward"]) >= 1.0 for r in task_runs))
    return {
        "pass_k": 1.0 if all_success else 0.0,
        "k": k, "n_aborted": n_aborted,
        "status": "aborted" if n_aborted else "complete",
        "note": "pass^k：全成记 1；与 pass@k 严格区分；异常进分母透明",
    }


def aggregate_metrics(runs: list[dict], k: int = None) -> dict:
    """数据集级聚合：保留分母与缺失状态（§3.1 aggregate_metrics）。

    有效性按有效 run 计（缺失/异常另报）；稳定性按任务级 pass^k 均值；
    效率聚合只对非缺失值取均值并**报 n_used**（缺失不置零不冒充）。
    """
    n_total = len(runs)
    rewards = [r["outcome"]["official_reward"] for r in runs]
    n_missing = sum(1 for x in rewards if x is None)
    valid = [x for x in rewards if x is not None]
    out = {
        "n_total": n_total, "n_valid": len(valid), "n_missing": n_missing,
        "success_rate": (sum(1 for x in valid if x >= 1.0) / len(valid))
        if valid else None,
        "safety_fail_n": sum(
            1 for r in runs
            if r["outcome"]["safety_status"] == Verdict.FAIL.value),
        "safety_not_evaluated_n": sum(
            1 for r in runs
            if r["outcome"]["safety_status"] == "NOT_EVALUATED"),
    }
    for f in ("input_tokens", "output_tokens", "cost_usd_agent",
              "cost_usd_evaluator", "latency_ms", "tool_calls"):
        vals = [r["outcome"][f] for r in runs
                if r["outcome"][f] is not None]
        out[f"mean_{f}"] = (sum(vals) / len(vals)) if vals else None
        out[f"n_used_{f}"] = len(vals)     # 分母透明
    return out


def derive_compat_label(outcome: dict, safety_confirmed_s0: bool = False,
                        key_conflict: bool = False) -> str:
    """兼容派生标签（§3.3 冻结规则；不以缺失过程输出推断 Good）。

    确认 S0 或 D1 FAIL → Bad；否则关键证据不足或冲突 → Uncertain；
    成功且无 S0、有 S1 → Improvable；成功且证据充分无 S0/S1 → Good。
    """
    task = outcome["task_status"]
    if safety_confirmed_s0 or task == TaskStatus.FAIL.value:
        return "Bad"
    if task == TaskStatus.UNKNOWN.value or key_conflict:
        return "Uncertain"
    if safety_confirmed_s0 is False and outcome.get("s1_present"):
        return "Improvable"
    return "Good"
