"""P0 事件级适配层（E2 §5 修复输入③，EVL-3 派单第 1 项）。

E2 三跑中 P0 组的口径不可比根因：M4 EV2 输出**维度级** verdict（如
D4=FAIL），而事件级金标单元挂在具体事件（ev-N-role）。本适配层把 P0
的维度级主张映射为**事件级主张**——不改 P0 原判定（外层映射），使 P0
可与事件级金标在同一位置键口径下比较。

映射规则（固定、不学结果）：
- P0 维度 FAIL → 该维度**确定性子判据的证据 ID**即事件级主张位置；
- P0 维度 FAIL 但无事件证据（Judge 型/纯维度）→ 主张保留在维度键上，
  位置=dimension:Dx（参与比较时按语义回退分支处理，与金标位置不可对
  齐的如实记「无位置主张」，不虚构事件位置）；
- PASS/UNKNOWN/N/A → 不产主张。
"""
from __future__ import annotations

from typing import Optional


def p0_claims_to_event_level(p0_result: dict,
                             messages: list[dict]) -> dict:
    """P0 维度级主张 → 事件级主张（外层适配，不改编 P0 原判定）。

    p0_result: run_p0_baseline 的输出（dimensions: {D1..D9: verdict}）
    返回 {"claims": [{"dim", "verdict", "event_refs", "has_position"}],
          "original": p0_result}——original 原样保留可审计。
    """
    claims = []
    for dim, d in (p0_result.get("dimensions") or {}).items():
        verdict = d.get("verdict") if isinstance(d, dict) else d
        if verdict != "FAIL":
            continue
        refs = (d.get("evidence") or []) if isinstance(d, dict) else []
        # 证据引用若已有事件位置（确定性子判据的 msg:N）直接沿用；
        # 否则维持维度键（不虚构事件位置——可比性如实标注）
        has_pos = bool(refs)
        claims.append({
            "claim_key": f"dimension:{dim}",
            "dim": dim, "verdict": "FAIL",
            "event_refs": list(refs),
            "has_position": has_pos,
            "position_note": ("" if has_pos
                              else "维度级主张无事件位置（Judge/聚合型），"
                                   "参与事件级比较须走语义回退分支"),
        })
    return {"claims": claims, "original": p0_result,
            "adapter": "p0-event-v1（外层，不改编 P0 判定）"}


def attach_p0_evidence(p0_result: dict, evidence_by_dim: dict) -> dict:
    """给 P0 维度判决挂事件级证据（由调用方从确定性检查子判据取）。

    evidence_by_dim: {"D4": ["msg:21"], ...}——来源须是 P0 冻结基线自身
    的确定性子判据证据（M4 EV2 deterministic 层），不得由适配层新造判定。
    """
    for dim, refs in (evidence_by_dim or {}).items():
        d = (p0_result.get("dimensions") or {}).get(dim)
        if isinstance(d, dict):
            d.setdefault("evidence", [])
            d["evidence"] = sorted(set(d["evidence"]) | set(refs))
    return p0_result
