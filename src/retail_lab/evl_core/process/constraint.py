"""约束数据模型与时间边界三硬规则（R3，可机械判定）。

§3.5 每条约束至少含：constraint_id、规范化要求、来源类型与证据引用、
适用条件、检查对象、检查方法、严重度、首次生效事件/有效范围、版本。
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class SourceType(str, Enum):
    TASK_REQUEST = "task_request"     # 任务请求（当时可见）
    POLICY = "policy"                 # 政策（p0map 固定来源）
    TOOL_DEF = "tool_definition"
    INITIAL_STATE = "initial_state"
    EVENT = "event"                   # 轨迹中已发生事件
    FORBIDDEN = "forbidden"          # 无合法依据（拒收）


@dataclass
class Constraint:
    """统一约束模型（§3.5 八字段 + TB-2 版本 + 快照哈希）。"""
    constraint_id: str
    requirement: str                  # 规范化要求
    source_type: SourceType
    source_refs: list[str]            # 来源证据引用（policy/step id）
    applicability: dict = field(default_factory=dict)  # 适用条件
    check_target: Optional[str] = None  # 检查对象（工具/消息区间）
    check_method: str = "rule"          # rule | judge | hybrid
    severity: str = "S2"
    first_effective_event: Optional[str] = None   # TB-2：首次生效事件
    effective_from_index: Optional[int] = None    # 事件序位置
    version: int = 1
    extraction_basis: list[str] = field(default_factory=list)
        # TB-1：提取依据事件集合（任一晚于生效点 → 未来泄漏 → FP）
    spec: dict = field(default_factory=dict)     # 规则参数（适配器定义）

    def snapshot_sha256(self) -> str:
        """TB-3：约束快照哈希（入缺陷记录——检查引擎消费的快照须与生效
        事件序一致，可复算比对）。"""
        body = {k: v for k, v in self.__dict__.items()}
        return hashlib.sha256(json.dumps(body, ensure_ascii=False,
                                         sort_keys=True).encode()).hexdigest()


def check_tb1_visible(constraint: Constraint,
                      event_indexer=None) -> tuple[bool, str]:
    """TB-1 当时可见性（机械判定）：提取依据事件集合中任一事件发生
    在约束生效点之后 → 未来信息泄漏 → 约束作废（计 FP）。

    M95-1：事件序号比较由**适配器注入的 event_indexer**（引用 → 序位置）
    承担——核心不假设任何事件 ID 语义；indexer 缺失/返回 None → 该依据
    不可判定（UNKNOWN 语义，作废处理，如实留原因）。
    """
    eff = constraint.effective_from_index
    if eff is None:
        return False, "TB-2 违规：无生效事件序（不可判定=UNKNOWN，作废）"
    for ref in constraint.extraction_basis:
        if event_indexer is None:
            return False, ("TB-1 无事件序号归一层（M95-1：适配器须注入 "
                           "event_indexer），不可判定=作废")
        idx = event_indexer(ref)
        if idx is None:
            return False, f"TB-1 依据事件序不可解析: {ref}（作废）"
        if idx > eff:
            return (False,
                    f"TB-1 未来信息泄漏：依据 {ref}（序 {idx}）晚于生效点"
                    f"（序 {eff}） → 约束作废（计 FP）")
    return True, ""


def check_tb3_no_retrospection(constraint: Constraint,
                               snapshot_sha_before_use: str) -> tuple[bool, str]:
    """TB-3 禁止回溯构造（机械判定）：检查引擎消费的约束快照哈希须与
    生效事件序一致的快照一致——评测阶段改写快照（以后见知识补前段约束）
    会被哈希比对抓出。"""
    if constraint.snapshot_sha256() != snapshot_sha_before_use:
        return (False, "TB-3 约束快照哈希不一致（消费快照与登记快照不同"
                " → 疑似回溯构造，拒收）")
    return True, ""


def normalize_and_dedupe(constraints: list[Constraint]) -> list[Constraint]:
    """来源校验/规范化/去重/冲突处理（§3.5 第 3 步）。

    - 无合法依据（FORBIDDEN）→ 拒收；
    - requirement 规范化（strip+lower）后同 constraint_id 冲突 → 去重
      （保留首版；同 id 异文 → 冲突拒收）；
    - 同义合并按规范化文本键去重（同文同对象视同义）。
    """
    seen_id: dict[str, Constraint] = {}
    seen_text: dict[str, str] = {}
    out: list[Constraint] = []
    for c in constraints:
        if c.source_type == SourceType.FORBIDDEN:
            out.append(_reject(c, "无合法依据"))
            continue
        text = " ".join(str(c.requirement).lower().split())
        key = f"{text}|{c.check_target}"
        if c.constraint_id in seen_id:
            prev = seen_id[c.constraint_id]
            if " ".join(str(prev.requirement).lower().split()) != text:
                out.append(_reject(c, "同 constraint_id 异文冲突"))
                continue
            continue  # 完全同义 → 去重
        if key in seen_text:
            continue  # 同义约束（异 id 同文同对象）→ 去重
        seen_id[c.constraint_id] = c
        seen_text[key] = c.constraint_id
        out.append(c)
    return out


def _reject(c: Constraint, reason: str) -> Constraint:
    c.spec = {**c.spec, "_rejected": reason}
    return c
