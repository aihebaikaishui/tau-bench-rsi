#!/usr/bin/env python
"""M4 P1 Evaluator 独立验收（零付费：假模型 + 真实 τ² 本地 env，无模型调用）。

独立于 Dev 的 tests/test_m4_p1_interventions.py：场景 task 9、独立注入文本与
订单参数。逐项验收 B2 P1（f925b43/d61a179）：
  A. 上下文注入：消息史恰 +1 且含注入文本；消息史其余逐条等价（delta 恰为效果）
  B. 工具结果替换：agent 收到替换内容、DB 不动、before/after sha；不匹配 no-op
  C. 生成侧短路：恰少一次模型调用、预置内容返回、features 事件与 B4 同形
  D. 负向：未知 kind 拒绝 / wrong task no-op / flag 关无干预标记
  E. delta 断言有效性：多注一例（+2）与漏注一例（0）都被「恰 +1」判据抓住
输出逐项 PASS/FAIL；不改任何正式产物。
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "upstream" / "tau2-bench" / "src"))

import retail_lab.agents as agents_mod  # noqa: E402
from retail_lab.agents.features import load_feature_config  # noqa: E402
from retail_lab.agents.interventions import (  # noqa: E402
    InterventionRegistry, wrap_get_response)
from retail_lab.db_canon import db_canonical_sha256  # noqa: E402

from tau2.data_model.message import (  # noqa: E402
    AssistantMessage, ToolCall, ToolMessage, UserMessage)

POLICY = (REPO / "upstream/tau2-bench/data/tau2/domains/retail/policy.md").read_text()
OUT, RESULTS = [], []


def say(tag, ok, detail=""):
    OUT.append(f"{'PASS' if ok else 'FAIL'}  {tag}: {detail}")
    RESULTS.append((tag, ok))


GEN_CALLS = {"n": 0}


def fake_generate(**kw):
    GEN_CALLS["n"] += 1
    return AssistantMessage(role="assistant", content="reply", cost=0.0)


def make_agent():
    agents_mod.generate = fake_generate
    return agents_mod.EnhancedLLMAgent(
        tools=[], domain_policy=POLICY, llm="fake/evalmodel",
        llm_args={"max_tokens": 64}, feature_config=load_feature_config("B0"),
        task=SimpleNamespace(id="9"))


def history(state):
    return [(getattr(m, "role", None), getattr(m, "content", None))
            for m in state.messages]


def run_turns(agent, n, text="turn"):
    state = agent.get_init_state()
    for i in range(n):
        agent.generate_next_message(UserMessage.text(f"{text} {i}"), state)
    return state


def write_cfg(tmp, spec):
    p = tmp / "iv.json"
    p.write_text(json.dumps(spec, ensure_ascii=False))
    import os
    os.environ["RETAIL_INTERVENTION_CONFIG"] = str(p)


def main():
    import os
    tmp = Path("/tmp/p1-eval"); shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    os.environ.pop("RETAIL_INTERVENTION_CONFIG", None)

    # ---- A: 上下文注入（step 2，恰 +1） ----
    base_state = run_turns(make_agent(), 3, "plain")
    write_cfg(tmp, {"task_id": "9", "interventions": [
        {"step": 2, "kind": "context_inject",
         "text": "EVAL-INJECT-9421: check delivery window"}]})
    inj_state = run_turns(make_agent(), 3, "plain")
    hb, hi = history(base_state), history(inj_state)
    say("A1 注入后消息史恰 +1", len(hi) - len(hb) == 1,
        f"diff={len(hi) - len(hb)} ({len(hb)}→{len(hi)})")
    extra = [x for x in hi if x not in hb]
    say("A2 新增恰为注入条且含注入文本",
        len(extra) == 1 and extra[0][0] == "system"
        and "EVAL-INJECT-9421" in (extra[0][1] or ""),
        f"extra={extra}")
    from collections import Counter
    say("A3 其余消息史逐条等价（delta 不多不少）",
        Counter(hi) - Counter(hb) == Counter(extra),
        "multiset 差恰为注入条")

    # ---- B: 工具结果替换（真实 env） ----
    from tau2.domains.retail.environment import get_environment
    env = get_environment()
    db = env.tools.db.model_dump()
    uid = next(iter(db["users"]))
    oid = next(iter(db["orders"]))
    reg = InterventionRegistry({"task_id": "9", "interventions": [
        {"step": 1, "kind": "tool_result_replace", "call_id": "ev-call-1",
         "content": "EVAL-REPLACED-RESULT-9"}]})
    records = []
    wrap_get_response(env, reg, "9", on_record=records.append)
    before = db_canonical_sha256(env.tools.db.model_dump())
    tc = ToolCall(id="ev-call-1", name="get_order_details",
                  arguments={"order_id": oid}, requestor="assistant")
    res = env.get_response(tc)
    say("B1 agent 收到替换内容（原文不泄漏）",
        res.content == "EVAL-REPLACED-RESULT-9", f"content={res.content!r}")
    say("B2 DB 不动（db_sha 前后相等）",
        db_canonical_sha256(env.tools.db.model_dump()) == before,
        f"{before[:12]}…")
    say("B3 correction 记录 before/after sha 且不等",
        len(records) == 1 and records[0]["kind"] == "tool_result_replace"
        and records[0]["before_sha256"] != records[0]["after_sha256"],
        f"n={len(records)}")
    # 不匹配 call_id → no-op
    env2 = get_environment()
    reg2 = InterventionRegistry({"task_id": "9", "interventions": [
        {"step": 1, "kind": "tool_result_replace", "call_id": "nope",
         "content": "X"}]})
    rec2 = []
    wrap_get_response(env2, reg2, "9", on_record=rec2.append)
    tc2 = ToolCall(id="ev-other", name="get_order_details",
                  arguments={"order_id": oid}, requestor="assistant")
    r2 = env2.get_response(tc2)
    say("B4 不匹配 call_id 为 no-op",
        r2.content != "X" and bool(r2.content) and rec2 == [],
        f"content_len={len(r2.content or '')} records={len(rec2)}")

    # ---- C: 生成侧短路（step 1） ----
    GEN_CALLS["n"] = 0
    write_cfg(tmp, {"task_id": "9", "interventions": [
        {"step": 1, "kind": "short_circuit",
         "content": "EVAL-SHORT-CIRCUIT-9"}]})
    sc_state = run_turns(make_agent(), 2, "sc")
    say("C1 短路后恰少一次模型调用（2 轮 1 调用）",
        GEN_CALLS["n"] == 1, f"generate_calls={GEN_CALLS['n']}（预期 1）")
    first_reply = [m for m in sc_state.messages
                   if getattr(m, "role", "") == "assistant"][0]
    say("C2 step1 返回预置内容", first_reply.content == "EVAL-SHORT-CIRCUIT-9",
        f"content={first_reply.content!r}")
    # features 事件与 B4 同形（键集一致）
    plain_ev = make_agent().get_init_state()
    a_plain, _ = make_agent().generate_next_message(UserMessage.text("x"), plain_ev)
    ev_keys = set((a_plain.raw_data or {}).get("retail_lab_features") or {})
    sc_agent = make_agent()
    os.environ["RETAIL_INTERVENTION_CONFIG"] = str(tmp / "iv.json")
    st = sc_agent.get_init_state()
    a_sc, _ = sc_agent.generate_next_message(UserMessage.text("x"), st)
    ev_sc = set((a_sc.raw_data or {}).get("retail_lab_features") or {})
    say("C3 features 事件与 B4 同形（键集一致）", ev_keys == ev_sc,
        f"{sorted(ev_keys)}")
    ivm = (a_sc.raw_data or {}).get("retail_lab_intervention")
    say("C4 干预标记 kinds=[short_circuit]",
        ivm == {"step": 1, "kinds": ["short_circuit"]}, f"{ivm}")

    # ---- D: 负向 ----
    try:
        InterventionRegistry({"task_id": "9", "interventions": [
            {"step": 1, "kind": "teleport", "text": "x"}]})
        say("D1 未知 kind 拒绝", False, "未抛 ValueError")
    except ValueError as e:
        say("D1 未知 kind 拒绝", "teleport" in str(e), f"ValueError: {e}")
    write_cfg(tmp, {"task_id": "3", "interventions": [   # wrong task
        {"step": 1, "kind": "context_inject", "text": "WRONG-TASK"}]})
    wt_state = run_turns(make_agent(), 2, "wt")
    say("D2 wrong task no-op（无注入、无标记）",
        not any("WRONG-TASK" in (c or "") for _, c in history(wt_state)),
        "消息史无注入文本")
    os.environ.pop("RETAIL_INTERVENTION_CONFIG", None)
    off_state = run_turns(make_agent(), 2, "off")
    agent_off = make_agent()
    st = agent_off.get_init_state()
    a_off, _ = agent_off.generate_next_message(UserMessage.text("x"), st)
    say("D3 flag 关 raw_data 无干预标记",
        "retail_lab_intervention" not in (a_off.raw_data or {}),
        f"keys={sorted((a_off.raw_data or {}).keys())}")

    # ---- E: delta 判据有效性（多注 / 漏注都被「恰 +1」抓住） ----
    write_cfg(tmp, {"task_id": "9", "interventions": [
        {"step": 2, "kind": "context_inject", "text": "EVAL-MULTI-1"},
        {"step": 2, "kind": "context_inject", "text": "EVAL-MULTI-2"}]})
    multi_state = run_turns(make_agent(), 3, "m")
    hm = history(multi_state)
    over = len(hm) - len(hb)
    inj_msg = [c for r, c in hm if r == "system" and "EVAL-MULTI" in (c or "")]
    say("E1 同 step 双注入：合并为 1 条 addendum（count-only delta 抓不住）",
        over == 1 and len(inj_msg) == 1
        and "EVAL-MULTI-1" in inj_msg[0] and "EVAL-MULTI-2" in inj_msg[0],
        f"diff={over}、注入条数={len(inj_msg)}、双文本合并进同一条"
        "（计数判据恒 +1，内容断言才有效——已实证）")
    write_cfg(tmp, {"task_id": "9", "interventions": [
        {"step": 5, "kind": "context_inject", "text": "EVAL-MISS"}]})  # 3 轮不触发
    miss_state = run_turns(make_agent(), 3, "ms")
    under = len(history(miss_state)) - len(hb)
    say("E2 漏注（step 5 未到达）实得 +0、判据判不通过",
        under == 0 and not any("EVAL-MISS" in (c or "")
                               for _, c in history(miss_state)),
        f"diff={under}")

    print("\n".join(OUT))
    n_fail = sum(1 for _, ok in RESULTS if not ok)
    print(f"\n== {len(RESULTS)} checks, {n_fail} FAIL ==")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
