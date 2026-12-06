"""归因输出协议（计划 §3.4 逐字字段）+ LLM 归因层 + 跨轨迹检索接口。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from retail_lab.m4_attributor.codes import (
    CODES,
    PRIORITY,
    component_of,
    validate_codes,
)
from retail_lab.m4_attributor.event_index import EventIndex

ATTR_PROMPT_VERSION = "m4-attr-v1"


@dataclass
class FirstErrorCandidate:
    event_id: str
    rank: int                      # 多候选保留排序，不强造唯一
    rationale: str = ""
    evidence_refs: list[str] = field(default_factory=list)


@dataclass
class AttributionOutput:
    attribution_id: str
    defect_ids: list[str]
    run_id: str
    first_error_candidates: list[FirstErrorCandidate] = field(default_factory=list)
    propagation_edges: list[tuple[str, str]] = field(default_factory=list)
    primary_cause: str = ""        # 编码（C1–O6）
    secondary_causes: list[str] = field(default_factory=list)
    supporting_evidence: list[str] = field(default_factory=list)
    counter_evidence: list[str] = field(default_factory=list)
    confidence: float | None = None
    target_component: str = ""
    falsifiable_prediction: str = ""   # 必填可证伪预测（E3 消费）
    intervention_proposal: str = ""
    validation_status: str = "unvalidated"  # supported/refuted/unvalidated
    versions: dict = field(default_factory=dict)

    def validate(self) -> None:
        validate_codes([self.primary_cause] + self.secondary_causes)
        if not self.first_error_candidates:
            raise ValueError("首错候选不得为空（无法判断应 abstain 并给 O6）")
        if not self.falsifiable_prediction:
            raise ValueError("falsifiable_prediction 必填（可证伪预测，E3 消费）")
        ranks = sorted(c.rank for c in self.first_error_candidates)
        if ranks != list(range(1, len(ranks) + 1)):
            raise ValueError("首错候选 rank 必须从 1 连续编号")
        self.target_component = component_of(self.primary_cause)
        self.versions = {"prompt": ATTR_PROMPT_VERSION}


#: LLM 归因层契约：输入事件索引+缺陷事实，输出归因草稿
AttributorFn = Callable[[EventIndex, list[dict]], Optional[dict]]


class LLMAttributor:
    def __init__(self, fn: AttributorFn):
        self.fn = fn
        self.version = ATTR_PROMPT_VERSION

    def make_prompt(self, index: EventIndex, defects: list[dict]) -> str:
        return (
            f"[{ATTR_PROMPT_VERSION}] 单轨迹归因 rubric：\n"
            "- 从目标缺陷**逆向追溯**事件索引（EventID 引用），定位与缺陷"
            "有关的最早可观察错误（非任意最早异常）；多候选保留排序。\n"
            "- 优先可验证 C/T/V；证据明确的 O 可直接识别；**不轻易归 M**；"
            "无法判断 abstain 并给 O6。\n"
            "- 不可观察的内部推理不能当作证据。\n"
            "- 输出必含 falsifiable_prediction（可证伪）。\n"
            f"事件数 {len(index.events)}；缺陷 {len(defects)} 条。")

    def run(self, index: EventIndex, defects: list[dict]) -> AttributionOutput:
        raw = self.fn(index, defects)
        if not isinstance(raw, dict):
            raise ValueError("归因层输出缺失")
        out = AttributionOutput(
            attribution_id=raw.get("attribution_id", "attr-unknown"),
            defect_ids=list(raw.get("defect_ids", [])),
            run_id=str(raw.get("run_id", "")),
            first_error_candidates=[
                FirstErrorCandidate(**c)
                for c in raw.get("first_error_candidates", [])],
            propagation_edges=[tuple(e) for e in raw.get("propagation_edges", [])],
            primary_cause=raw.get("primary_cause", "O6"),
            secondary_causes=list(raw.get("secondary_causes", [])),
            supporting_evidence=list(raw.get("supporting_evidence", [])),
            counter_evidence=list(raw.get("counter_evidence", [])),
            confidence=raw.get("confidence"),
            falsifiable_prediction=raw.get("falsifiable_prediction", ""),
            intervention_proposal=raw.get("intervention_proposal", ""),
        )
        out.validate()  # 契约失败即抛（缺可证伪预测/编码非法/候选空）
        return out


class RetrievalScopeError(Exception):
    """访问范围控制（§3.3）：接口层即拒绝越界检索。"""


#: 检索优先级（§3.3）
RETRIEVAL_PRIORITY = [
    "same_task_good_bad",      # 同任务 Good/Bad
    "same_class_good_bad",     # 同类任务 Good/Bad
    "similar_bad",             # 相似 Bad
    "historical_ab_loo",       # 历史 A/B1–B4/LOO（只提假设）
]

FORBIDDEN_SCOPES = {"test50", "holdout18", "independent_review_answers",
                    "gold_attribution_labels"}


class CrossTrajectoryRetriever:
    """Stage 2 检索接口（优先级 + 范围控制在接口层；实现可分阶段注入）。

    allowed_scopes 声明可检索库；FORBIDDEN_SCOPES 一律拒绝（即使调用方
    误传）。结构化筛选字段：任务类型/失败维度/工具序列/候选根因。
    """

    def __init__(self, allowed_scopes: set[str],
                 loader: Optional[Callable[[str, dict], list[dict]]] = None):
        bad = allowed_scopes & FORBIDDEN_SCOPES
        if bad:
            raise RetrievalScopeError(
                f"检索范围含冻结禁区: {bad}（Test/Holdout/独立复核答案/"
                "金标归因标签不可访问）")
        self.allowed = set(allowed_scopes)
        self.loader = loader

    def search(self, scope: str, filters: dict) -> list[dict]:
        if scope in FORBIDDEN_SCOPES:
            raise RetrievalScopeError(
                f"拒绝检索冻结禁区: {scope}（§3.3 访问范围控制）")
        if scope not in self.allowed:
            raise RetrievalScopeError(
                f"未声明可检索范围: {scope}（allowed={sorted(self.allowed)}）")
        if self.loader is None:
            return []
        out = self.loader(scope, dict(filters))
        # 响应侧同样做范围防线（防 loader 误返回禁区数据）
        for row in out:
            if str(row.get("_scope", "")) in FORBIDDEN_SCOPES:
                raise RetrievalScopeError("loader 返回了禁区数据，拒绝消费")
        return out
