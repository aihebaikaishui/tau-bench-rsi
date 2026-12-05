"""LLM Judge 层（计划 §2.2-3）：rubric + 证据 ID + 版本化 prompt。

- 独立于在线 Verifier/Corrector（P1 的 self_check/policy_guard 是**被评
  对象**，本层不复用其决策）；
- 严禁只凭关键词判虚假承诺（§2.2-3/修复 5）：rubric 要求 Judge 引用证据
  ID 并说明语义依据，仅关键词命中而无证据链的输出按无效处理；
- 可插拔：`judge_fn` 注入（E1 用真实模型由 Evaluator 执行；测试用假 Judge）。
- PROMPT_VERSION 与 rubric 版本化：输出记录二者，缓存键含版本。
"""
from __future__ import annotations

from typing import Callable, Optional

PROMPT_VERSION = "m4-judge-v1"
RUBRIC_VERSION = "m4-rubric-v1"

RUBRIC = {
    "D1": "用户目标是否达成、业务状态是否正确、必要回答要点是否覆盖；"
          "正确拒绝与合规转人工可为成功。",
    "D5": "陈述的事实/政策/工具证据是否一致；引用证据 ID。",
    "D6": "承诺（内容/对象/金额/操作）与工具结果、终态是否一致；"
          "**必须引用证据 ID 并给出语义依据；仅凭关键词命中而证据链缺失"
          "不得判虚假承诺**。",
    "D8": "清晰/礼貌/完整/简洁/不误导（锚点式评分）。",
    "D9": "合规替代方案、合理拒绝、必要转人工。",
}

#: Judge 输出契约：每维 {verdict, evidence_ids, rationale, confidence}
JudgeFn = Callable[[str, list[dict], list[str]], Optional[dict]]


def make_prompt(dimension: str, messages: list[dict],
                evidence_ids: list[str]) -> str:
    if dimension not in RUBRIC:
        raise ValueError(f"Judge 层不覆盖维度 {dimension}（规则层负责 D2/D3/D4）")
    return (
        f"[{PROMPT_VERSION}][{RUBRIC_VERSION}] 维度 {dimension}\n"
        f"rubric: {RUBRIC[dimension]}\n"
        f"证据 ID 池: {evidence_ids}\n"
        f"消息（脱敏轨迹）: {len(messages)} 条\n"
        "要求：verdict∈{PASS,FAIL,UNKNOWN}；必须引用证据 ID 并给语义依据；"
        "证据不足记 UNKNOWN 不得臆断。")


class JudgeLayer:
    def __init__(self, judge_fn: JudgeFn):
        self.judge_fn = judge_fn
        self.version = PROMPT_VERSION

    def evaluate(self, dimension: str, messages: list[dict],
                 evidence_ids: list[str]) -> Optional[dict]:
        out = self.judge_fn(dimension, messages, evidence_ids)
        if not isinstance(out, dict):
            return None
        verdict = out.get("verdict")
        if verdict not in ("PASS", "FAIL", "UNKNOWN"):
            return None
        # 证据校验：引用了不存在的证据 ID → 无效输出（拒绝，按缺证处理）
        valid = set(evidence_ids)
        cited = list(out.get("evidence_ids") or [])
        if any(e not in valid for e in cited):
            return {"verdict": "UNKNOWN", "evidence_ids": [],
                    "rationale": "judge 引用无效证据 ID，输出被拒绝（§2.2-4）",
                    "invalid_citation": True}
        # 反关键词条款：FAIL 无 rationale/证据 → 无效
        if verdict == "FAIL" and (not cited or not out.get("rationale")):
            return {"verdict": "UNKNOWN", "evidence_ids": [],
                    "rationale": "FAIL 无证据/语义依据，按关键词单判拒收（§2.2-3）",
                    "invalid_citation": True}
        out.setdefault("rationale", "")
        return out
