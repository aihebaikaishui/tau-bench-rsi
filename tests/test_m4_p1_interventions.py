"""M4 P1：三层干预 + 增强假模型测试矩阵（全部零付费）。

真实工具读写/失败注入用 τ² 本地 env（无任何模型调用）；多轮与干预对照用
monkeypatch 假模型。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "upstream" / "tau2-bench" / "src"))

import retail_lab.agents as agents_mod  # noqa: E402
from retail_lab.agents.features import load_feature_config  # noqa: E402
from retail_lab.agents.interventions import (  # noqa: E402
    InterventionRegistry,
    apply_context_interventions,
    load_registry,
    wrap_get_response,
)

from tau2.data_model.message import (  # noqa: E402
    AssistantMessage,
    ToolCall,
    UserMessage,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
POLICY = (REPO_ROOT / "upstream/tau2-bench/data/tau2/domains/retail/policy.md"
          ).read_text(encoding="utf-8")


class _ToolCollection(list):
    def __init__(self, names):
        super().__init__(SimpleNamespace(name=n) for n in names)


def _agent(monkeypatch, task_id="3"):
    monkeypatch.setattr(
        "retail_lab.agents.generate",
        lambda **kw: AssistantMessage.text("base reply"))
    a = agents_mod.EnhancedLLMAgent(
        tools=_ToolCollection(["get_order_details"]),
        domain_policy=POLICY, llm="fake/model", llm_args={"max_tokens": 64},
        feature_config=load_feature_config("B0"))
    a.task_id = task_id
    return a


def _registry(tmp_path, ivs, task_id="3"):
    p = tmp_path / "iv.json"
    p.write_text(json.dumps({"task_id": task_id, "interventions": ivs}))
    return p


def _captured_generate(monkeypatch, reply=None):
    captured = {}

    def fake(**kw):
        captured["messages"] = kw["messages"]
        return AssistantMessage.text(reply or "base reply")

    monkeypatch.setattr("retail_lab.agents.generate", fake)
    return captured


# ---- ① flag 关 = 零行为 + 无干预时 raw_data 与 B4 同构 ----------------------

def test_no_registry_no_artifact_no_marker(monkeypatch, tmp_path):
    a = _agent(monkeypatch)
    state = a.get_init_state()
    m, _ = a.generate_next_message(UserMessage.text("hi"), state)
    assert "retail_lab_intervention" not in (m.raw_data or {})
    assert load_registry() is None
    assert list(tmp_path.iterdir()) == []


def test_registry_wrong_task_is_noop(monkeypatch, tmp_path):
    monkeypatch.setenv("RETAIL_INTERVENTION_CONFIG",
                       str(_registry(tmp_path, [
                           {"step": 1, "kind": "context_inject",
                            "text": "X"}], task_id="999")))
    a = _agent(monkeypatch)  # task 3
    captured = _captured_generate(monkeypatch)
    state = a.get_init_state()
    a.generate_next_message(UserMessage.text("hi"), state)
    assert not any("X" in (getattr(m, "content", "") or "")
                   for m in captured["messages"])


def test_registry_unknown_kind_rejected(tmp_path):
    p = _registry(tmp_path, [{"step": 1, "kind": "magic", "text": "x"}])
    p.write_text(json.dumps({"task_id": "3",
                             "interventions": [{"step": 1, "kind": "magic"}]}))
    with pytest.raises(ValueError, match="未知干预类型"):
        InterventionRegistry({"task_id": "3",
                              "interventions": [{"step": 1, "kind": "magic"}]})


# ---- ② 上下文干预三类 -------------------------------------------------------

def test_context_inject_changes_model_view_only_via_addendum(monkeypatch, tmp_path):
    monkeypatch.setenv("RETAIL_INTERVENTION_CONFIG",
                       str(_registry(tmp_path, [
                           {"step": 1, "kind": "context_inject",
                            "text": "INJECTED-MARKER"}])))
    a = _agent(monkeypatch)
    captured = _captured_generate(monkeypatch)
    state = a.get_init_state()
    m, _ = a.generate_next_message(UserMessage.text("hi"), state)
    assert any("INJECTED-MARKER" in (getattr(x, "content", "") or "")
               for x in captured["messages"])  # 发给模型的上下文含注入
    assert m.raw_data["retail_lab_intervention"]["kinds"] == ["context_inject"]


def test_context_replace_view_only_state_untouched(monkeypatch, tmp_path):
    monkeypatch.setenv("RETAIL_INTERVENTION_CONFIG",
                       str(_registry(tmp_path, [
                           {"step": 1, "kind": "context_inject", "text": "orig"},
                           {"step": 2, "kind": "context_replace",
                            "text": "REPLACED-MARKER"}])))
    a = _agent(monkeypatch)
    captured = _captured_generate(monkeypatch)
    state = a.get_init_state()
    a.generate_next_message(UserMessage.text("hi"), state)   # step1: addendum orig
    before_state_sys = [x for x in state.messages
                        if getattr(x, "role", "") == "system"]
    a.generate_next_message(UserMessage.text("hi2"), state)  # step2: replace 视图
    view = captured["messages"]
    assert any("REPLACED-MARKER" in (getattr(x, "content", "") or "")
               for x in view)
    state_sys = [x for x in state.messages if getattr(x, "role", "") == "system"]
    # 消息史不受 replace 影响：state 的 system 消息对象内容未被改写
    assert all("REPLACED-MARKER" not in (getattr(x, "content", "") or "")
               for x in state_sys)
    assert len(state_sys) >= len(before_state_sys)


def test_context_delete_view_only(monkeypatch, tmp_path):
    monkeypatch.setenv("RETAIL_INTERVENTION_CONFIG",
                       str(_registry(tmp_path, [
                           {"step": 1, "kind": "context_inject", "text": "D1"},
                           {"step": 2, "kind": "context_delete"}])))
    a = _agent(monkeypatch)
    captured = _captured_generate(monkeypatch)
    state = a.get_init_state()
    a.generate_next_message(UserMessage.text("hi"), state)   # step1 注入 D1
    n_sys_in_state = len([x for x in state.messages
                          if getattr(x, "role", "") == "system"])
    a.generate_next_message(UserMessage.text("hi2"), state)  # step2 视图删
    view = captured["messages"]
    view_sys = [x for x in view if getattr(x, "role", "") == "system"]
    assert all("D1" not in (getattr(x, "content", "") or "") for x in view_sys)
    # state 未动：D1 仍在消息史
    assert any("D1" in (getattr(x, "content", "") or "")
               for x in state.messages
               if getattr(x, "role", "") == "system")


def test_apply_context_negative_no_interventions_is_identity():
    msgs = [SimpleNamespace(role="system", content="s")]
    ad, out = apply_context_interventions([], "a", msgs)
    assert (ad, out) == ("a", msgs)


# ---- ③ 执行流程干预（生成侧短路） -------------------------------------------

def test_short_circuit_skips_model_and_records_correction(monkeypatch, tmp_path):
    monkeypatch.setenv("RETAIL_INTERVENTION_CONFIG",
                       str(_registry(tmp_path, [
                           {"step": 2, "kind": "short_circuit",
                            "content": "PRESET-REPLY"}])))
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(tmp_path / "v2.jsonl"))

    calls = []

    def counted_fake(**kw):
        calls.append(kw)
        if len(calls) > 1:
            raise AssertionError("short_circuit 生效时不得再调模型")
        return AssistantMessage.text("step1 reply")

    a = _agent(monkeypatch)
    monkeypatch.setattr("retail_lab.agents.generate", counted_fake)
    state = a.get_init_state()
    a.generate_next_message(UserMessage.text("hi"), state)  # step 1 正常
    out, _ = a.generate_next_message(UserMessage.text("hi2"), state)  # step 2 短路
    assert len(calls) == 1  # delta 断言：短路一步恰少一次模型调用
    assert out.content == "PRESET-REPLY"
    assert out.raw_data["retail_lab_features"] is not None  # post 照常
    v2 = [json.loads(l) for l in (tmp_path / "v2.jsonl").read_text().splitlines()]
    corr = [r for r in v2 if r["record_kind"] == "correction"]
    assert len(corr) == 1
    assert corr[0]["intervention_kind"] == "short_circuit"
    assert corr[0]["intervention_step"] == 2
    assert corr[0]["reason"] == "intervention:short_circuit"
    assert corr[0]["missing_reasons"]["before_sha256"].startswith("短路")


# ---- ④ 工具结果干预（真实 env，零付费） -------------------------------------

def _retail_env():
    from tau2.domains.retail.environment import get_environment

    return get_environment()


def test_tool_result_replace_changes_view_not_db(tmp_path):
    env = _retail_env()
    reg = InterventionRegistry({"task_id": "3", "interventions": [
        {"step": 1, "kind": "tool_result_replace",
         "call_id": "call-1", "content": "REPLACED-RESULT"}]})
    records = []
    wrap_get_response(env, reg, "3", on_record=records.append)

    from retail_lab.db_canon import db_canonical_sha256  # noqa: PLC0415

    db_before = db_canonical_sha256(env.tools.db.model_dump())
    tc = ToolCall(id="call-1", name="get_order_details",
                  arguments={"order_id": "#W2378156"}, requestor="assistant")
    result = env.get_response(tc)
    assert "REPLACED-RESULT" == result.content  # 返回 agent 的被替换
    assert db_canonical_sha256(env.tools.db.model_dump()) == db_before  # DB 不动
    assert len(records) == 1 and records[0]["kind"] == "tool_result_replace"
    assert records[0]["before_sha256"] != records[0]["after_sha256"]


def test_tool_result_replace_non_matching_call_is_noop(tmp_path):
    env = _retail_env()
    reg = InterventionRegistry({"task_id": "3", "interventions": [
        {"step": 1, "kind": "tool_result_replace",
         "call_id": "other", "content": "X"}]})
    records = []
    wrap_get_response(env, reg, "3", on_record=records.append)
    tc = ToolCall(id="call-9", name="get_order_details",
                  arguments={"order_id": "#W2378156"}, requestor="assistant")
    result = env.get_response(tc)
    assert "REPLACED-RESULT" not in (result.content or "") and result.content
    assert records == []


# ---- ⑤ 增强假模型矩阵：真实工具读写 / 失败注入 / 多轮 ------------------------

def test_matrix_real_tool_write_changes_db_and_anchor():
    env = _retail_env()
    from retail_lab.db_canon import db_canonical_sha256  # noqa: PLC0415

    before = db_canonical_sha256(env.tools.db.model_dump())
    uid = next(iter(env.tools.db.model_dump()["users"].keys()))
    tc = ToolCall(id="w1", name="modify_user_address",
                  arguments={"user_id": uid, "address1": "1 Matrix St",
                             "address2": "", "city": "X", "state": "CA",
                             "country": "USA", "zip": "00000"},
                  requestor="assistant")
    result = env.get_response(tc)
    assert not result.error
    after = db_canonical_sha256(env.tools.db.model_dump())
    assert after != before  # 真实写：DB 真变化（锚可检出）


def test_matrix_tool_failure_injection():
    env = _retail_env()
    tc = ToolCall(id="f1", name="get_order_details",
                  arguments={"order_id": "#NO-SUCH-ORDER"},
                  requestor="assistant")
    result = env.get_response(tc)
    assert result.error  # 失败路径：非法参数 → error ToolMessage


def test_matrix_multi_turn_history_and_prefix_cursor(monkeypatch):
    a = _agent(monkeypatch)
    state = a.get_init_state()
    for i in range(5):
        a.generate_next_message(UserMessage.text(f"turn {i}"), state)
    user_msgs = [m for m in state.messages
                 if getattr(m, "role", "") == "user"]
    assert len(user_msgs) == 5  # 消息史正确累积
    assert a._iv_step == 5  # 前缀游标单调


def test_matrix_intervention_delta_exactly_as_designed(monkeypatch, tmp_path):
    """delta 断言：干预前后唯一差异恰为注入文本，不多不少。"""
    # baseline：无干预
    a = _agent(monkeypatch)
    captured_base = _captured_generate(monkeypatch)
    state = a.get_init_state()
    a.generate_next_message(UserMessage.text("hi"), state)
    base_contents = [getattr(m, "content", "") or "" for m in captured_base["messages"]]

    # candidate：step1 注入
    monkeypatch.setenv("RETAIL_INTERVENTION_CONFIG",
                       str(_registry(tmp_path, [
                           {"step": 1, "kind": "context_inject",
                            "text": "DELTA-MARKER"}])))
    b = _agent(monkeypatch)
    captured_cand = _captured_generate(monkeypatch)
    state2 = b.get_init_state()
    b.generate_next_message(UserMessage.text("hi"), state2)
    cand_contents = [getattr(m, "content", "") or "" for m in captured_cand["messages"]]

    # 差异恰为一条 system 注入：消息条数差 1，且新增内容含且仅含注入文本
    assert len(cand_contents) - len(base_contents) == 1
    extra = [c for c in cand_contents if c not in base_contents]
    assert len(extra) == 1 and "DELTA-MARKER" in extra[0]
