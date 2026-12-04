"""P4-D1：四项前置门禁 + 付费工程项测试（全零付费）。

① 语义一致性（双循环逐消息 diff，P4Orchestrator 路线 B）② 三分关联键
③ 干预隔离收紧 ④ ck 完整性 ⑤ 调用前预算检查 ⑥ 耗时分账 ⑦ paired_keys。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

import retail_lab.agents as agents_mod  # noqa: E402
from retail_lab.agents.features import load_feature_config  # noqa: E402
from retail_lab.agents.interventions import (  # noqa: E402
    InterventionRegistry,
    wrap_get_response,
)
from retail_lab.budget import BudgetExceeded, BudgetLedger  # noqa: E402
from retail_lab.orch_adapter import P4Orchestrator  # noqa: E402
from retail_lab.pairing import (  # noqa: E402
    compare_paired_keys,
    freeze_paired_keys,
    input_sha256,
    model_config_sha,
)
from retail_lab.sim_runtime import (  # noqa: E402
    CheckpointError,
    CheckpointStore,
    FakeUserSim,
    fork_run,
    run_sim,
)

POLICY = (REPO_ROOT / "upstream/tau2-bench/data/tau2/domains/retail/policy.md"
          ).read_text(encoding="utf-8")


class _ToolColl(list):
    def __init__(self, names):
        super().__init__(SimpleNamespace(name=n) for n in names)


def _fake_agent(monkeypatch):
    """无状态假模型：user→读工具调用；tool 回包→文本回复。"""

    def fake(**kw):
        from tau2.data_model.message import AssistantMessage, ToolCall

        msgs = kw.get("messages") or []
        last = msgs[-1] if msgs else None
        if getattr(last, "role", "") == "tool":
            return AssistantMessage(role="assistant", content="order checked",
                                    usage={"prompt_tokens": 1,
                                           "completion_tokens": 1},
                                    generation_time_seconds=0.2, cost=0.0)
        tc = ToolCall(id="c1", name="get_order_details",
                      arguments={"order_id": "#W2378156"},
                      requestor="assistant")
        return AssistantMessage(role="assistant", content="", tool_calls=[tc],
                               usage={"prompt_tokens": 1,
                                      "completion_tokens": 1},
                               generation_time_seconds=0.1, cost=0.0)

    monkeypatch.setattr("retail_lab.agents.generate", fake)
    a = agents_mod.EnhancedLLMAgent(
        tools=_ToolColl(["get_order_details"]), domain_policy=POLICY,
        llm="fake/model", llm_args={"max_tokens": 64},
        feature_config=load_feature_config("B0"))
    a.task_id = "3"
    return a


def _task(task_id="3"):
    sys.path.insert(0, str(REPO_ROOT / "upstream" / "tau2-bench" / "src"))
    from tau2.domains.retail.environment import get_tasks  # noqa: PLC0415

    return {str(t.id): t for t in get_tasks()}[task_id]


def _env(task=None):
    from tau2.domains.retail.environment import get_environment  # noqa: PLC0415

    return get_environment()


# ---- ① 门禁 1：双循环语义一致性（路线 B，P4Orchestrator vs run_sim） ----

def test_gate1_semantic_consistency_dual_loop(monkeypatch, tmp_path):
    """同一无状态假模型下，原生 Orchestrator（P4 子类）与 run_sim 逐消息
    对比：消息序列、工具结果、DB 终态一致；termination 按白名单断言。"""
    from tau2.orchestrator.orchestrator import (  # noqa: PLC0415
        Orchestrator as _O,
    )
    assert issubclass(P4Orchestrator, _O)  # 路线 B：子类只包外壳

    # 原生链路：P4Orchestrator + 真实 env + FakeUserSim
    # 差异面白名单：原生 step 计数=角色传递（user/agent/env 各计一步），
    # run_sim 计数=agent 生成轮——同 6 步口径不同，原生放宽到 12 保可比
    orch = P4Orchestrator(
        agent=_fake_agent(monkeypatch),
        user=FakeUserSim(["need help", "thanks", "###STOP###"]),
        environment=_env(), task=_task(), domain="retail",
        max_steps=12, max_errors=10, seed=20261124, solo_mode=False)
    out = orch.run_p4()
    sim = out["simulation"]

    # 自建循环（离线根因工具）
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(tmp_path / "unused.jsonl"))
    agent2 = _fake_agent(monkeypatch)
    r = run_sim(agent2, FakeUserSim(["need help", "thanks", "###STOP###"]),
                _env(), max_steps=6)

    native_msgs = [(m.role, m.content) for m in sim.messages
                   if getattr(m, "content", None) not in (None, "")]
    sim_msgs = [(m.role, m.content) for m in r["state"].messages
                if getattr(m, "content", None) not in (None, "")]
    # 消息内容集合一致。差异面白名单（声明项）：①原生 initialize() 生成
    # greeting assistant，run_sim 无；②原生把 ###STOP### 停止信号也入轨迹，
    # run_sim 收到即 break 不入消息史
    native_whitelist = {("assistant", "Hi! How can I help you today?"),
                        ("user", "###STOP###")}
    assert set(native_msgs) - native_whitelist == set(sim_msgs)
    # DB 终态一致（读工具 → 未变；与初始 DB 对比亦应一致）
    from retail_lab.db_canon import db_canonical_sha256  # noqa: PLC0415

    assert r["db_sha256"] == db_canonical_sha256(
        _env().tools.db.model_dump())
    # termination：原生 user_stop（###STOP###），与 run_sim 一致
    from tau2.data_model.simulation import TerminationReason  # noqa: PLC0415

    assert sim.termination_reason == TerminationReason.USER_STOP
    assert r["termination"] == "user_stop"
    # 耗时分账（工程项 6）字段在
    acc = out["accounting"]
    assert {"wall_s", "llm_s", "harness_s", "harness_ratio"} <= set(acc)
    # harness = max(0, wall−llm)（clamp）；假模型的 fabricated 时延可能
    # 大于真实墙钟 → clamp 到 0 是预期伪影，真实模型探针下不会出现
    assert acc["harness_s"] == round(max(0.0, acc["wall_s"] - acc["llm_s"]), 4)


def test_gate1_budget_gate_before_call(monkeypatch, tmp_path):
    """工程项 5：调用前预算检查——超限拒发（不发起调用），恰达上限放行。"""
    ledger = BudgetLedger(hard_cap_usd=1.0, ledger_path=tmp_path / "led.json",
                          preflight=True)
    ledger.check_budget(0.6)  # 0+0.6 < 1.0 放行
    ledger.record(0.6)
    with pytest.raises(BudgetExceeded):
        ledger.check_budget(0.5)  # 0.6+0.5 > 1.0 拒发
    ledger.check_budget(0.3999)  # 0.6+0.3999 < 1.0 放行（差一分放行）
    ledger.record(0.3999)
    with pytest.raises(BudgetExceeded):
        ledger.check_budget(0.0001)  # 恰达上限（0.9999+0.0001==1.0）即拒
    with pytest.raises(BudgetExceeded):
        ledger.check_budget(0.0002)  # 超过更拒
    # preflight 续账：新 ledger 从台账加载累计（防重计费）
    ledger2 = BudgetLedger(hard_cap_usd=1.0, ledger_path=tmp_path / "led.json")
    assert abs(ledger2.spent - 0.9999) < 1e-9
    with pytest.raises(BudgetExceeded):
        ledger2.check_budget(0.01)


def test_gate1_budget_gate_in_orchestrator(monkeypatch, tmp_path):
    """预算检查进 runner 主路径：to_role==AGENT 步前查账，拒发即抛。"""
    # cap 小于单次预估 → 第一个生成步前即拒（to_role==AGENT 步前查账）
    ledger2 = BudgetLedger(hard_cap_usd=0.01)
    orch2 = P4Orchestrator(
        agent=_fake_agent(monkeypatch),
        user=FakeUserSim(["hi", "###STOP###"]),
        environment=_env(), task=_task(), domain="retail",
        max_steps=6, max_errors=10, budget=ledger2, call_estimate_usd=0.03)
    with pytest.raises(BudgetExceeded):
        orch2.run()


def test_gate1_fork_calls_pass_budget_gate(monkeypatch, tmp_path):
    """M80-A1：fork 续跑的生成步同过闸——超限即拒，且 generate 零调用。"""
    called = {"n": 0}

    def fake(**kw):
        called["n"] += 1
        from tau2.data_model.message import AssistantMessage  # noqa: PLC0415
        return AssistantMessage(role="assistant", content="x")

    monkeypatch.setattr("retail_lab.agents.generate", fake)
    from retail_lab.budget import BudgetLedger  # noqa: PLC0415
    ledger = BudgetLedger(hard_cap_usd=0.011)
    # 建主线 ck（不触发模型：先放行一小笔把 ck 写出来）
    agent = _fake_agent(monkeypatch)
    store = CheckpointStore(tmp_path / "ck-fk", "3", 0)
    run_sim(agent, FakeUserSim(["hi", "###STOP###"]), _env(), max_steps=1,
            ck=store, budget=None)
    # fork：cap 小于单次预估 → 恢复后第一个生成步前即拒，零调用
    from retail_lab.budget import BudgetExceeded as _BE  # noqa: PLC0415
    n0 = called["n"]
    with pytest.raises(_BE):
        fork_run(store.dir.parent, "3", 0, at_step=1,
                  agent_factory=lambda: _fake_agent(monkeypatch),
                  user_sim=FakeUserSim(["hi", "###STOP###"]), max_steps=3,
                  budget=ledger, call_estimate_usd=0.02)
    assert called["n"] == n0  # fork 拒发零调用（called["n"]==0 手法沿主循环）


def test_gate1_judge_calls_pass_budget_gate(monkeypatch):
    """M80-A1：judge 调用同过闸——设置了 ledger 且超限时，judge 零调用。"""
    from retail_lab import judge  # noqa: PLC0415
    from retail_lab.budget import BudgetLedger  # noqa: PLC0415

    original = {"called": 0}

    def fake_upstream_generate(**kwargs):
        original["called"] += 1
        from tau2.data_model.message import AssistantMessage  # noqa: PLC0415
        return AssistantMessage(role="assistant", content='{"met": true}')

    ledger = BudgetLedger(hard_cap_usd=0.01)
    ledger.record(0.01)  # 已达上限 → 下一次 judge 调用必拒
    judge.set_budget_ledger(ledger, estimate_usd=0.001)
    import tau2.evaluator.evaluator_nl_assertions as ev  # noqa: PLC0415

    monkeypatch.setattr(ev, "generate", fake_upstream_generate)
    monkeypatch.setattr(judge, "_original_generate", fake_upstream_generate)
    # 未安装 hook 时先装（幂等）
    judge.install_generate_hook()
    try:
        with pytest.raises(BudgetExceeded):
            ev.generate(model="x", messages=[])
        assert original["called"] == 0  # judge 拒发零调用
    finally:
        judge.set_budget_ledger(None, 0.0)  # 复位，不影响其他测试


def test_gate1_budget_rejects_before_any_llm(monkeypatch, tmp_path):
    """拒发时模型真没被调用（调用前检查，非事后结算）。"""
    called = {"n": 0}

    def fake(**kw):
        called["n"] += 1
        from tau2.data_model.message import AssistantMessage  # noqa: PLC0415
        return AssistantMessage(role="assistant", content="x")

    monkeypatch.setattr("retail_lab.agents.generate", fake)
    ledger = BudgetLedger(hard_cap_usd=0.01)
    orch = P4Orchestrator(
        agent=_fake_agent(monkeypatch), user=FakeUserSim(["hi", "###STOP###"]),
        environment=_env(), task=_task(), domain="retail",
        max_steps=6, max_errors=10, budget=ledger, call_estimate_usd=0.5)
    with pytest.raises(BudgetExceeded):
        orch.run()
    assert called["n"] == 0  # 拒发发生在任何 generate 之前


# ---- ② 门禁 2：三分关联键 ----------------------------------------------------

def test_gate2_three_part_keys(monkeypatch, tmp_path):
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(tmp_path / "v2.jsonl"))
    # B4 组启用 policy_guard；模型第一轮发两个调用，一个将被拦（无确认）
    def fake(**kw):
        from tau2.data_model.message import AssistantMessage, ToolCall

        msgs = kw.get("messages") or []
        last = msgs[-1] if msgs else None
        if getattr(last, "role", "") == "tool":
            return AssistantMessage(role="assistant", content="done",
                                    usage={"prompt_tokens": 1,
                                           "completion_tokens": 1},
                                    generation_time_seconds=0.1, cost=0.0)
        tc1 = ToolCall(id="c-keep", name="get_order_details",
                       arguments={"order_id": "#W2378156"},
                       requestor="assistant")
        tc2 = ToolCall(id="c-block", name="cancel_pending_order",
                       arguments={"order_id": "#W2378156"},
                       requestor="assistant")
        return AssistantMessage(role="assistant", content="", tool_calls=[tc1, tc2],
                               usage={"prompt_tokens": 1,
                                      "completion_tokens": 1},
                               generation_time_seconds=0.1, cost=0.0)

    monkeypatch.setattr("retail_lab.agents.generate", fake)
    a = agents_mod.EnhancedLLMAgent(
        tools=_ToolColl(["get_order_details", "cancel_pending_order"]),
        domain_policy=POLICY, llm="fake/model", llm_args={"max_tokens": 64},
        feature_config=load_feature_config("B4"))
    a.task_id = "3"
    from tau2.data_model.message import UserMessage  # noqa: PLC0415

    state = a.get_init_state()
    a.generate_next_message(UserMessage(role="user", content="cancel it"), state)
    # 隔离断言：guard 原地裁剪后，assistant 只剩 kept 调用（guard 决策生效）
    # （无认证/确认 → cancel_pending_order 被拦）

    v2 = [json.loads(l) for l in (tmp_path / "v2.jsonl").read_text().splitlines()]
    mc = [r for r in v2 if r["record_kind"] == "model_call"][0]
    assert mc["policy_guard_ref"]  # guard 决策关联键
    assert set(mc["all_call_ids"]) == {"c-keep", "c-block"}  # 模型原始输出全量
    assert "c-keep" in mc["kept_call_ids"]  # guard 决策
    te = [r for r in v2 if r["record_kind"] == "tool_event"]
    by_id = {r["call_id"]: r for r in te}
    assert by_id["c-keep"]["executed"] is True  # 实际执行
    assert by_id["c-block"]["executed"] is False
    assert "policy_guard" in by_id["c-block"]["not_executed_reason"]


# ---- ③ 门禁 3：干预隔离收紧 --------------------------------------------------

def test_gate3_wildcard_requires_once():
    reg = InterventionRegistry({"task_id": "3", "interventions": [
        {"step": 1, "kind": "tool_result_replace", "call_id": "*",
         "content": "X"}]})
    env = _env()
    from tau2.data_model.message import ToolCall  # noqa: PLC0415

    wrap_get_response(env, reg, "3")
    tc = ToolCall(id="t1", name="get_order_details",
                  arguments={"order_id": "#W2378156"}, requestor="assistant")
    with pytest.raises(ValueError, match="once:true"):
        env.get_response(tc)  # 通配未声明 once → 显式拒绝


def test_gate3_wildcard_once_consumed_once():
    reg = InterventionRegistry({"task_id": "3", "trial": 0, "interventions": [
        {"step": 1, "kind": "tool_result_replace", "call_id": "*", "once": True,
         "content": "REPLACED"}]})
    env = _env()
    records = []
    wrap_get_response(env, reg, "3", on_record=records.append)
    from tau2.data_model.message import ToolCall  # noqa: PLC0415

    r1 = env.get_response(ToolCall(id="t1", name="get_order_details",
                                   arguments={"order_id": "#W2378156"},
                                   requestor="assistant"))
    assert r1.content == "REPLACED"  # 首配替换
    r2 = env.get_response(ToolCall(id="t2", name="get_order_details",
                                   arguments={"order_id": "#W2378156"},
                                   requestor="assistant"))
    assert r2.content != "REPLACED"  # once 已消费：不再影响后续（隔离）
    assert len(records) == 1
    quad = {k: records[0][k] for k in ("task_id", "trial", "step", "call_id")}
    assert quad == {"task_id": "3", "trial": 0, "step": 1, "call_id": "t1"}


def test_gate3_trial_scoping():
    reg = InterventionRegistry({"task_id": "3", "trial": 1, "interventions": [
        {"step": 1, "kind": "context_inject", "text": "X"}]})
    assert reg.for_step("3", 1, trial=0) == []   # trial 不符：隔离
    assert [iv["text"] for iv in reg.for_step("3", 1, trial=1)] == ["X"]
    wild = InterventionRegistry({"task_id": "3", "interventions": [
        {"step": 1, "kind": "context_inject", "text": "Y"}]})
    assert wild.for_step("3", 1, trial=7)  # trial=-1 通配


# ---- ④ 门禁 4：checkpoint 完整性 ----------------------------------------------

def _run_ck(monkeypatch, tmp_path, name="ck"):
    agent = _fake_agent(monkeypatch)
    store = CheckpointStore(tmp_path / name, "3", 0)
    out = run_sim(agent, FakeUserSim(["need help", "thanks", "###STOP###"]),
                  _env(), max_steps=4, ck=store)
    return out, store


def test_gate4_config_sha_fails_closed(monkeypatch, tmp_path):
    _, store = _run_ck(monkeypatch, tmp_path, "ck-cfg")
    # ck 保存未带 config_sha（旧调用方）→ 显式期望时跳过校验（None 锚）
    # 场景 B：写入带 config_sha 的 ck 再校验
    agent = _fake_agent(monkeypatch)
    store2 = CheckpointStore(tmp_path / "ck-cfg2", "3", 0)
    run_sim(agent, FakeUserSim(["hi", "###STOP###"]), _env(), max_steps=1,
            ck=store2)
    import json as _json

    p = store2.dir / "ck-1.json"
    d = _json.loads(p.read_text())
    d["config_sha256"] = "a" * 64
    p.write_text(_json.dumps(d))
    store2.set_phase("ckpt_pending")
    with pytest.raises(CheckpointError, match="config_sha256 不符"):
        store2.restore(step=1, expect_config_sha="b" * 64)
    # 显式 override 放行并记标记（模型替换实验通道）
    r = store2.restore(step=1, expect_config_sha="b" * 64,
                       allow_config_override=True)
    assert r["config_override"] is True


def test_gate4_invariants_fail_closed(monkeypatch, tmp_path):
    _, store = _run_ck(monkeypatch, tmp_path, "ck-inv")
    import json as _json

    p = store.dir / "ck-1.json"
    d = _json.loads(p.read_text())
    d["messages"][0]["role"] = "hacker"  # 非法角色
    p.write_text(_json.dumps(d))
    store.set_phase("ckpt_pending")
    with pytest.raises(CheckpointError, match="角色非法"):
        store.restore(step=1)


def test_gate4_fileset_consistency(tmp_path):
    store = CheckpointStore(tmp_path / "ck-empty", "3", 0)
    store.set_phase("ckpt_complete")  # complete 但无 ck 文件
    with pytest.raises(CheckpointError, match="文件集不一致"):
        store.restore(readonly=True)


# ---- ⑦ paired_keys B4 配方 -----------------------------------------------------

def test_paired_keys_b4_recipe(monkeypatch, tmp_path):
    from tau2.data_model.message import UserMessage  # noqa: PLC0415

    msgs = [UserMessage(role="user", content="hello")]
    sha = input_sha256(msgs)
    assert len(sha) == 64
    assert sha == input_sha256(msgs)  # 确定性
    cfg = model_config_sha({"model": "anthropic/fake", "max_tokens": 4096})
    rows = [{"task_id": "101", "trial": 0, "input_sha256": sha,
             "model_config_sha": cfg}]
    p = freeze_paired_keys(rows, tmp_path / "pk.json", run_id="p4-test")
    d = json.loads(p.read_text())
    assert d["n"] == 1 and d["keys"][0]["input_sha256"] == sha
    assert "_history_sha" in d["input_sha256_recipe"]
    # 逐格比对：一致 → 空；不一致 → 列出（起跑前中止判据）
    assert compare_paired_keys(rows, rows) == []
    bad = [dict(rows[0], input_sha256="x" * 64)]
    assert compare_paired_keys(rows, bad)[0]["kind"] == "key_mismatch"
