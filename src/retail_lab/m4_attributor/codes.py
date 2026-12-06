"""两级 30 类编码（计划 §3.1 原编码不变）+ 组件映射（§3.4）。

规则（§3.1）：优先调查可验证 C/T/V；证据明确的 O 可直接识别；避免轻易
归 M；无法判断 abstain/O6。组件映射是候选，不是补丁授权。
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from retail_lab.m4_attributor.event_index import EventIndex


class CauseLevel(str, Enum):
    C = "C"  # 上下文
    T = "T"  # 工具
    V = "V"  # 验证纠正
    M = "M"  # 模型
    O = "O"  # 其他


@dataclass(frozen=True)
class CauseCode:
    code: str
    level: CauseLevel
    label: str
    component: str  # 组件映射（候选）


_CAUSES: list[CauseCode] = [
    CauseCode("C1", CauseLevel.C, "Prompt 缺失或歧义", "Context"),
    CauseCode("C2", CauseLevel.C, "知识缺失或过时", "RAG"),
    CauseCode("C3", CauseLevel.C, "检索相关性或完备性不足", "RAG"),
    CauseCode("C4", CauseLevel.C, "历史记忆及状态信息丢失", "State Tracking"),
    CauseCode("C5", CauseLevel.C, "Skill 加载或内容错误", "Skills"),
    CauseCode("C6", CauseLevel.C, "上下文冲突、噪声或截断", "Context"),
    CauseCode("T1", CauseLevel.T, "工具缺失或不可用", "Tool Routing"),
    CauseCode("T2", CauseLevel.T, "工具选择错误", "Tool Routing"),
    CauseCode("T3", CauseLevel.T, "工具参数错误", "工具参数"),
    CauseCode("T4", CauseLevel.T, "Schema 或描述缺陷", "工具接口"),
    CauseCode("T5", CauseLevel.T, "SQL/API 执行错误", "工具接口"),
    CauseCode("T6", CauseLevel.T, "工具结果或解析错误", "工具接口"),
    CauseCode("V1", CauseLevel.V, "验证维度缺失", "Policy Guard"),
    CauseCode("V2", CauseLevel.V, "错误漏检", "Self-check"),
    CauseCode("V3", CauseLevel.V, "正确结果误判", "Self-check"),
    CauseCode("V4", CauseLevel.V, "纠正策略错误", "Self-check"),
    CauseCode("V5", CauseLevel.V, "纠正引入新错误", "Self-check"),
    CauseCode("V6", CauseLevel.V, "纠正后未重新验证", "Self-check"),
    CauseCode("M1", CauseLevel.M, "意图与指令理解不足", "模型及配置"),
    CauseCode("M2", CauseLevel.M, "推理与规划不足", "模型及配置"),
    CauseCode("M3", CauseLevel.M, "指令遵循不足", "模型及配置"),
    CauseCode("M4", CauseLevel.M, "工具调用能力不足", "模型及配置"),
    CauseCode("M5", CauseLevel.M, "长上下文利用不足", "模型及配置"),
    CauseCode("M6", CauseLevel.M, "输出不稳定", "模型及配置"),
    CauseCode("O1", CauseLevel.O, "Runtime/Harness", "Runtime"),
    CauseCode("O2", CauseLevel.O, "状态管理与流程编排", "Runtime"),
    CauseCode("O3", CauseLevel.O, "外部环境与服务异常", "环境"),
    CauseCode("O4", CauseLevel.O, "数据集或评估器", "评测器"),
    CauseCode("O5", CauseLevel.O, "User Simulator", "User Simulator"),
    CauseCode("O6", CauseLevel.O, "未知或复合原因", "—"),
]

CODES: dict[str, CauseCode] = {c.code: c for c in _CAUSES}
#: 优先级（§3.1）：可验证 C/T/V 优先，O 须证据明确，M 不轻易归
PRIORITY = {CauseLevel.C: 0, CauseLevel.T: 0, CauseLevel.V: 0,
            CauseLevel.O: 1, CauseLevel.M: 2}


def validate_codes(codes: list[str]) -> None:
    unknown = [c for c in codes if c not in CODES]
    if unknown:
        raise ValueError(f"未知归因编码: {unknown}（合法集合=两级 30 类+abstain/O6）")


def component_of(code: str) -> str:
    validate_codes([code])
    return CODES[code].component


def rank_priority(codes: list[str]) -> list[str]:
    """按 §3.1 优先级排序：C/T/V > O > M（同级保持原序）。"""
    return sorted(codes, key=lambda c: PRIORITY[CODES[c].level])


def check_m_reluctance(primary: str) -> bool:
    """M 为主根因须额外证据（避免轻易归 M）；返回是否合规。"""
    return not primary.startswith("M") or primary in ("M6",)  # M6 输出不稳定
    # 有明确证据的 M 判定由 LLM 层引用证据 ID；此函数只做结构性提醒
