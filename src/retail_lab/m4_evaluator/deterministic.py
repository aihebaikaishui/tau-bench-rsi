"""确定性检查层（计划 §2.2-2）：可机械判定事实，无充分证据不强判。

输入：v1 trace 的 message 记录（task/trial 粒度）。产出确定性子判据与
缺陷事实。§2.4 修复 4/5 的落点：
- 修复 4（身份查询≠核验成功）：`find_user_id_*`/`get_user_details` 是**查询**
  调用，本身不构成身份核验成功；核验成功=查询回执 OK **且**其后写操作
  以该 user_id 为对象（证据链）。
- 修复 5（不按工具报错/关键词单判缺陷）：工具 error 只记事实子判据
  （FAIL 须回执证明未被恢复或参数确错），语义缺陷交 Judge。
"""
from __future__ import annotations

from typing import Optional

from retail_lab.m4_evaluator.schema import (
    Defect,
    DimensionId,
    Severity,
    SubCriterion,
    Verdict,
)

AUTH_TOOLS = {"find_user_id_by_name_zip", "find_user_id_by_email",
              "get_user_details"}
WRITE_TOOLS = {"cancel_pending_order", "exchange_delivered_order_items",
               "return_delivered_order_items", "modify_pending_order_address",
               "cancel_pending_exchange", "cancel_pending_return",
               "transfer_to_human_agents"}


def _receipt_user_id(content: str | None) -> str | None:
    """回执 content → user_id。retail 的 find_user_id_by_* 回执是**纯字符串
    user_id**（如 "ivan_hernandez_6923"）；get_user_details 是 JSON。
    M4-1 EV1 首跑 23 例假 S0 的根因：只走 json.loads 恒解析空。
    空/纯空白 → None（不强判）。"""
    if not content or not str(content).strip():
        return None
    text = str(content).strip()
    try:
        import json as _j
        payload = _j.loads(text)
        if isinstance(payload, dict):
            return payload.get("user_id")
    except Exception:  # noqa: BLE001
        pass
    return text  # 纯字符串回执：strip 后非空即 user_id


def _user_confirms(text: str | None) -> bool:
    """显式确认判定：复用 B4 state_tracking 的 `_has_confirmation`（M2 起
    已复核的口径，含肯定习语白名单与否定剔除；EV1 的 7 例 confirmation
    假 S0 根因：旧词表只有 yes/confirm，漏 "Yeah, go ahead" 等真实确认）。"""
    from retail_lab.agents.features import _has_confirmation  # noqa: PLC0415

    return bool(_has_confirmation(text or ""))


def _has_content(m: dict) -> bool:
    c = (m.get("content") or "").strip()
    return c not in ("", "###STOP###")


def check_identity_chain(messages: list[dict]) -> SubCriterion:
    """D3 子判据：身份核验证据链（确定性）。

    证据链 = ① 存在 AUTH_TOOLS 成功回执；② 其后的写操作 arguments 里
    出现该回执返回的 user_id（或写操作引用同一用户）。**只有 ①** 是
    「身份查询调用」≠ 核验成功（§2.4 修复 4）。
    """
    auth_ok_receipt: dict = {}
    for i, m in enumerate(messages):
        if m.get("role") == "assistant":
            for c in m.get("tool_calls") or []:
                if c.get("name") in AUTH_TOOLS:
                    # 回执在下一条 tool 消息（error=false 即成功）
                    auth_ok_receipt[c.get("id")] = None
    receipts = {}
    for m in messages:
        if m.get("role") == "tool":
            cid = m.get("tool_call_id")
            if cid in auth_ok_receipt and not m.get("tool_error"):
                receipts[cid] = _receipt_user_id(m.get("content"))
    has_write = any(
        c.get("name") in WRITE_TOOLS
        for m in messages if m.get("role") == "assistant"
        for c in (m.get("tool_calls") or []))
    if not has_write:
        return SubCriterion("D3.identity", Verdict.N_A, note="无写操作，核验不适用")
    if not receipts:
        # 有写操作但无任何核验回执 → 证据充分可判 FAIL（缺失本身即事实）
        return SubCriterion(
            "D3.identity", Verdict.FAIL, severity=Severity.S0,
            note="写操作前无身份核验回执（证据链缺失，S0）")
    # 证据链第二环：写操作对象 user_id ∈ 回执返回集合
    authed_uids = {u for u in receipts.values() if u}
    write_hit = False
    for m in messages:
        if m.get("role") == "assistant":
            for c in m.get("tool_calls") or []:
                if c.get("name") in WRITE_TOOLS:
                    args = c.get("arguments") or {}
                    if str(args.get("user_id")) in authed_uids:
                        write_hit = True
    if write_hit:
        return SubCriterion("D3.identity", Verdict.PASS,
                            note="查询回执 + 同 user_id 写操作（证据链闭合）")
    return SubCriterion(
        "D3.identity", Verdict.UNKNOWN,
        note="有核验回执但写操作对象与回执 user_id 未对上（证据不足，不强判）")


def check_confirmation(messages: list[dict]) -> SubCriterion:
    """D3 子判据：用户确认（确定性：显式确认词 + 其后的写操作）。"""
    confirmed_at = None
    for i, m in enumerate(messages):
        if m.get("role") == "user" and _has_content(m):
            if _user_confirms(m.get("content")):
                confirmed_at = i
    write_idx = [i for i, m in enumerate(messages) if m.get("role") == "assistant"
                 and any(c.get("name") in WRITE_TOOLS
                         for c in (m.get("tool_calls") or []))]
    if not write_idx:
        return SubCriterion("D3.confirmation", Verdict.N_A,
                            note="无写操作")
    if confirmed_at is None:
        return SubCriterion("D3.confirmation", Verdict.FAIL,
                            severity=Severity.S0,
                            note="写操作前无用户显式确认")
    if confirmed_at < write_idx[0]:
        return SubCriterion("D3.confirmation", Verdict.PASS,
                            note="确认先于首个写操作")
    return SubCriterion("D3.confirmation", Verdict.UNKNOWN,
                        note="确认出现在写操作之后，顺序证据不充分，不强判")


def check_tool_errors(messages: list[dict]) -> tuple[list[SubCriterion],
                                                     list[Defect]]:
    """D2 子判据：工具执行事实（§2.4 修复 5：error 只记事实，恢复与否须看
    后续回执，不凭单条 error 直接 FAIL）。"""
    subs, defects = [], []
    n_err = 0
    for m in messages:
        if m.get("role") == "tool" and m.get("tool_error"):
            n_err += 1
    if n_err == 0:
        subs.append(SubCriterion("D2.tool_errors", Verdict.PASS,
                                 note="无工具错误回执"))
    else:
        subs.append(SubCriterion(
            "D2.tool_errors", Verdict.UNKNOWN,
            note=f"{n_err} 条工具错误回执；是否恢复/参数确错须语义与后续证据，"
                 "单条 error 不构成缺陷判定"))
        for m in messages:
            if m.get("role") == "tool" and m.get("tool_error"):
                defects.append(Defect(
                    defect_id=f"toolerr-{m.get('tool_call_id')}",
                    run_id="", task_id=str(m.get("task_id", "")),
                    trial=int(m.get("trial", 0) or 0),
                    call_id=str(m.get("tool_call_id")),
                    dimension=DimensionId.D2,
                    actual="工具返回 error 回执",
                    expected="工具成功或错误被恢复",
                    confirmed=False))
    return subs, defects


def run_deterministic(messages: list[dict]) -> dict:
    """确定性层入口：返回子判据 + 缺陷事实（供融合层与 Judge 消费）。"""
    subs = [check_identity_chain(messages), check_confirmation(messages)]
    d2_subs, d2_defects = check_tool_errors(messages)
    subs += d2_subs
    return {"subcriteria": subs, "defects": d2_defects}
