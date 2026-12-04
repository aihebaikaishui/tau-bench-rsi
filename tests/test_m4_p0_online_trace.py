"""M4 P0：trace_v2 在线产出（flag 默认关）+ 三缺陷修复负向测试。

全部本地假模型（monkeypatch generate），零付费。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from check_trace_completeness import check  # noqa: E402

import retail_lab.agents as agents_mod  # noqa: E402
from retail_lab.agents.features import load_feature_config  # noqa: E402
from retail_lab.agents.online_trace import get_emitter  # noqa: E402
from retail_lab.trace_v2 import export_from_v1  # noqa: E402

from tau2.data_model.message import (  # noqa: E402
    AssistantMessage,
    ToolMessage,
    UserMessage,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
POLICY = (REPO_ROOT / "upstream/tau2-bench/data/tau2/domains/retail/policy.md"
          ).read_text(encoding="utf-8")


def _fake_db():
    return {"users": {"u1": {"user_id": "u1", "name": "x"}},
            "orders": {}, "products": {}, "carts": {}}


class _ToolCollection(list):
    """模拟上游 env.tools：可迭代（带 name）+ 挂 db（ToolCollection 形状）。"""

    def __init__(self, names):
        super().__init__(SimpleNamespace(name=n) for n in names)
        self.db = SimpleNamespace(model_dump=lambda: _fake_db())


def _tools(*names):
    return _ToolCollection(list(names))


def _agent(monkeypatch, group="B0"):
    monkeypatch.setattr(
        "retail_lab.agents.generate",
        lambda **kw: AssistantMessage.text("ok"))
    return agents_mod.EnhancedLLMAgent(
        tools=_tools("get_order_details"),
        domain_policy=POLICY,
        llm="fake/model",
        llm_args={"max_tokens": 64},
        feature_config=load_feature_config(group),
    )


# ---- ⑤ flag 关 = 磁盘零工件 + 默认路径逐字节等价 --------------------------

def test_flag_off_zero_artifacts_and_byte_equal(monkeypatch, tmp_path):
    a = _agent(monkeypatch)
    state = a.get_init_state()
    out1, _ = a.generate_next_message(UserMessage.text("hello"), state)
    ev_off = out1.raw_data["retail_lab_features"]
    # flag 关：零磁盘工件（先断言再开 flag）
    assert list(tmp_path.iterdir()) == []

    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(tmp_path / "v2.jsonl"))
    b = _agent(monkeypatch)
    state2 = b.get_init_state()
    out2, _ = b.generate_next_message(UserMessage.text("hello"), state2)
    ev_on_nointervention = out2.raw_data["retail_lab_features"]

    # 未启用干预（只开 trace）时 features 事件逐字节等价（B4 语义不变）
    assert json.dumps(ev_off, sort_keys=True) == \
        json.dumps(ev_on_nointervention, sort_keys=True)


def test_flag_on_emits_all_hook_records(monkeypatch, tmp_path):
    out = tmp_path / "v2.jsonl"
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(out))
    monkeypatch.setenv("RETAIL_TRACE_V2_RUN_ID", "p0-test")

    call = {"id": "c1", "name": "get_order_details", "arguments": {"user_id": "u1"}}

    def fake_generate(**kw):
        msgs = kw["messages"]
        if not any(getattr(m, "tool_calls", None) for m in msgs):
            from tau2.data_model.message import ToolCall
            tc = ToolCall(id="c1", name="get_order_details",
                          arguments={"user_id": "u1"}, requestor="assistant")
            am = AssistantMessage(role="assistant", content="", tool_calls=[tc],
                                  usage={"prompt_tokens": 3, "completion_tokens": 2},
                                  generation_time_seconds=0.25, cost=0.0)
            return am
        return AssistantMessage(role="assistant", content="done", cost=0.0)

    monkeypatch.setattr("retail_lab.agents.generate", fake_generate)
    agent = agents_mod.EnhancedLLMAgent(
        tools=_tools("get_order_details"), domain_policy=POLICY,
        llm="fake/model", llm_args={"max_tokens": 64},
        feature_config=load_feature_config("B0"))
    state = agent.get_init_state()
    m1, _ = agent.generate_next_message(UserMessage.text("hello"), state)
    # tool 回包（第二轮）：result 侧 tool_event
    agent.generate_next_message(ToolMessage(id="c1", role="tool",
                                           content='{"user_id": "u1"}'), state)

    recs = [json.loads(l) for l in out.read_text().splitlines()]
    kinds = [r["record_kind"] for r in recs]
    assert kinds.count("context") == 1
    assert kinds.count("model_call") == 2
    assert kinds.count("tool_event") == 2  # call 侧 1 + result 侧 1
    assert kinds.count("environment") == 2  # 逐 step db 轻锚
    ctx = recs[0]
    assert ctx["system_prompt_sha256"]  # 缺件 ③ 修复：非 null
    mc = [r for r in recs if r["record_kind"] == "model_call"]
    assert mc[0]["usage"]["prompt_tokens"] == 3
    assert mc[0]["latency_ms"] == 250  # 0.25s → 250ms
    assert mc[0]["context_ref"] is not None
    anchors = [r for r in recs if r["record_kind"] == "environment"]
    assert all(r["db"] is None and r["db_sha256"] for r in anchors)
    assert m1.raw_data["retail_lab_features"] is not None  # B4 事件不受影响
    assert get_emitter("3") is not None  # env 门生效


# ---- 新证据独立单测（不靠判据脚本自证） ----------------------------------

def test_db_anchor_recomputes_from_live_env(tmp_path, monkeypatch):
    out = tmp_path / "v2.jsonl"
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(out))
    e = get_emitter("3")
    e.emit_context([], [])
    tools = SimpleNamespace(db=SimpleNamespace(model_dump=lambda: _fake_db()))
    e.emit_db_anchor(tools, step=1)
    from retail_lab.db_canon import db_canonical_sha256  # noqa: PLC0415

    rec = json.loads(out.read_text().splitlines()[-1])
    assert rec["db_sha256"] == db_canonical_sha256(_fake_db())  # live 复算一致
    # 篡改负向：DB 变化 → 新锚不同（锚可检出状态漂移）
    tools2 = SimpleNamespace(db=SimpleNamespace(
        model_dump=lambda: {**_fake_db(), "orders": {"o9": {}}}))
    e2 = get_emitter("3")
    e2.emit_context([], [])
    e2.emit_db_anchor(tools2, step=1)
    rec2 = json.loads(out.read_text().splitlines()[-1])
    assert rec2["db_sha256"] != rec["db_sha256"]


def test_prompt_sha_recomputes(tmp_path, monkeypatch):
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(tmp_path / "v2.jsonl"))
    e = get_emitter("3")
    sysmsgs = [SimpleNamespace(role="system", content="You are retail agent.")]
    e.emit_context(sysmsgs, [])
    from retail_lab.trace_v2 import sha256_text  # noqa: PLC0415

    rec = json.loads((tmp_path / "v2.jsonl").read_text().splitlines()[0])
    assert rec["system_prompt_sha256"] == sha256_text("You are retail agent.")
    # 多条 system 拼接
    e2 = get_emitter("4")
    e2.emit_context(sysmsgs + [SimpleNamespace(role="system", content="Policy.")], [])
    rec2 = json.loads((tmp_path / "v2.jsonl").read_text().splitlines()[-1])
    assert rec2["system_prompt_sha256"] == \
        sha256_text("You are retail agent.Policy.")


# ---- 在线 vs 离线（export_from_v1）共有字段一致性 -------------------------

def test_online_offline_common_field_consistency(monkeypatch, tmp_path):
    out = tmp_path / "v2.jsonl"
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(out))
    monkeypatch.setenv("RETAIL_TRACE_V2_RUN_ID", "consistency-run")
    monkeypatch.setenv("RETAIL_TRACE_V2_GROUP", "B")

    def fake_generate(**kw):
        from tau2.data_model.message import ToolCall
        tc = ToolCall(id="c1", name="get_order_details",
                      arguments={"user_id": "u1"}, requestor="assistant")
        return AssistantMessage(role="assistant", content="", tool_calls=[tc],
                               usage={"prompt_tokens": 3, "completion_tokens": 2},
                               generation_time_seconds=0.25, cost=0.0)

    monkeypatch.setattr("retail_lab.agents.generate", fake_generate)
    agent = agents_mod.EnhancedLLMAgent(
        tools=_tools("get_order_details"), domain_policy=POLICY,
        llm="anthropic/fake", llm_args={"max_tokens": 64},
        feature_config=load_feature_config("B0"))
    state = agent.get_init_state()
    agent.generate_next_message(UserMessage.text("hello"), state)

    online = [json.loads(l) for l in out.read_text().splitlines()]
    # 用同一消息序列构造 v1 记录 → 离线导出
    meta = {"record_kind": "run_meta", "run_id": "consistency-run",
            "exp_id": "cons", "group": "B", "mode": "experiment",
            "data_source": "test", "created_at": "t",
            "upstream_commit": "0" * 40, "upstream_version": "v",
            "task_split": "test", "task_ids": ["3"], "seed": 0,
            "num_trials": 1, "max_steps": 8}
    v1 = [meta,
          {"record_kind": "message", "task_id": "3", "trial": 0, "turn_idx": 0,
           "role": "user", "actor": "user_simulator", "content": "hello",
           "tool_calls": None, "tool_call_id": None, "usage": None,
           "cost_usd": 0.0},
        {"record_kind": "message", "task_id": "3", "trial": 0, "turn_idx": 1,
         "role": "assistant", "actor": "agent", "content": "",
         "tool_calls": [{"id": "c1", "name": "get_order_details",
                         "arguments": {"user_id": "u1"},
                         "requestor": "assistant"}],
         "tool_call_id": None, "usage": {"prompt_tokens": 3,
                                         "completion_tokens": 2},
         "generation_time_seconds": 0.25, "cost_usd": 0.0},
          {"record_kind": "run_end", "finished_at": "t", "n_simulations": 1,
           "n_scored": 1, "n_not_evaluated": 0, "n_infra_error": 0,
           "n_errors": 0, "tokens_by_role": {}, "cost_by_role_usd": {},
           "price_table_version": "test"}]
    offline = export_from_v1(
        v1, {"frozen": {"agent": {"model": "anthropic/fake"}}})
    on_mc = [r for r in online if r["record_kind"] == "model_call"][0]
    off_mc = [r for r in offline if r["record_kind"] == "model_call"][0]
    # 共有字段：usage / cost / model / provider / tool 参数
    assert on_mc["usage"] == off_mc["usage"]
    assert on_mc["cost_usd"] == off_mc["cost_usd"]
    assert on_mc["model"] == off_mc["model"] == "fake"
    assert on_mc["provider"] == off_mc["provider"] == "anthropic"
    on_tc = [r for r in online if r["record_kind"] == "tool_event"][0]
    off_tc = [r for r in offline if r["record_kind"] == "tool_event"
              and r.get("arguments_sha256")][0]
    assert on_tc["arguments_sha256"] == off_tc["arguments_sha256"]
    # 差异表（在线独有，不算不一致但显式列出）
    diff = {"run_end": "在线产出不含 run_end（run 级由 v1 路径负责）",
            "call_id": "在线用 step 序号命名，离线用 turn 序号命名",
            "tool_name(result 侧)": "在线无 call 回看记 unknown，离线从 v1 链回填",
            "messages_sha256": "构造源不同（在线=agent 实际 prompt，离线=v1 记录切片），不可比（Evaluator 漏项 4）",
            "step db 锚 / system_prompt_sha256": "在线独有新证据（离线导出为 null/无）"}
    assert set(diff) == {"run_end", "call_id", "tool_name(result 侧)",
                        "messages_sha256", "step db 锚 / system_prompt_sha256"}
    # Evaluator 漏项 1/2/5 已随 P0 收尾修复：latency_ms 离线换算补值、
    # tool_calls 空值归一（[]≡None，response_sha256 可比）、result 侧
    # error 走顶层字段（result_sha256 可比）、response_content_sha256 在线补传。
    off_lat = [r for r in offline if r["record_kind"] == "model_call"][0]["latency_ms"]
    assert off_lat == 250  # v1 generation_time_seconds=0.25 → 250ms（不再 null）
    on_rc = on_mc["response_content_sha256"]
    assert on_rc == off_mc["response_content_sha256"]
    assert on_mc["response_sha256"] == off_mc["response_sha256"]


# ---- 判据三缺陷修复的篡改负向 ---------------------------------------------

def _v2_base() -> list[dict]:
    from retail_lab.trace_v2 import TraceV2Recorder  # noqa: PLC0415

    r = TraceV2Recorder(
        run_id="neg", exp_id="neg", group="dry-run", mode="experiment",
        data_source="neg", created_at="t", upstream_commit="0" * 40,
        upstream_version="v", task_split="neg", task_ids=["3"], seed=0,
        num_trials=1, max_steps=2, frozen_sha256="", source_run_id="neg")
    ctx = r.context(task_id="3", trial=0, context_id="3-0-ctx",
                    system_prompt_sha256="a" * 64, history_sha256="b" * 64)
    call = r.model_call(task_id="3", trial=0, call_id="3-0-c1", actor="agent",
                        model="m", provider="p", messages_sha256="c" * 64,
                        response_sha256="d" * 64, usage={"input_tokens": 1},
                        cost_usd=0.0, latency_ms=1, context=ctx)
    t1 = r.tool_event(task_id="3", trial=0, call_id="tc-1", tool_name="get",
                       selected="get", arguments={"x": 1}, evidence_refs=r.refs(call))
    t2 = r.tool_event(task_id="3", trial=0, call_id="tc-1", tool_name="get",
                       result={"content": "ok"}, evidence_refs=r.refs(t1))
    env = r.environment(task_id="3", trial=0, environment_id="f-3-0",
                        phase="final", db_sha256=None, db=None)
    ver = r.verification(task_id="3", trial=0, verification_id="3-0-assert-0",
                         object="nl_assertion", dimension="native", verdict="PASS",
                         evidence_refs=r.refs(call))
    r.evaluation(task_id="3", trial=0, case_label="Good", gate={}, dimensions={},
                 native={"reward": 1.0}, evidence_refs=r.refs(env, ver))
    return r.finish(finished_at="t", n_simulations=1, n_scored=1, n_not_evaluated=0,
                    n_infra_error=0, n_errors=0, tokens_by_role={},
                    cost_by_role_usd={}, cost_total_usd=0.0,
                    price_table_version="neg")


def test_negative_orphan_result_now_fails():
    recs = _v2_base()
    # 注入孤儿 result（无 call 侧）——修复前不进 FAIL 判定
    from retail_lab.trace_v2 import TraceV2Recorder  # noqa: PLC0415

    orphan = dict([r for r in recs if r["record_kind"] == "tool_event"][1])
    orphan["record_sha256"] = "x" * 64
    lines, n_bad = check([*recs, orphan], v1_path=None)
    text = "\n".join(lines)
    assert n_bad >= 1
    assert "orphan" in text


def test_negative_forward_reference_now_fails():
    recs = _v2_base()
    # 把 evaluation 的 ref 指向排在它之后的记录（前向引用）
    later = dict(recs[0])  # run_meta 副本排在 evaluation 之后
    later["record_sha256"] = "9" * 64
    ev = next(r for r in recs if r["record_kind"] == "evaluation")
    ev["evidence_refs"] = [{"record_sha256": "9" * 64,
                            "record_kind": "run_meta", "locator": {}}]
    ordered = []
    for r in recs:
        ordered.append(r)
        if r is ev:
            ordered.append(later)  # 目标记录在引用者之后 → 前向引用
    lines, n_bad = check(ordered, v1_path=None)
    text = "\n".join(lines)
    assert n_bad >= 1
    assert "forward_ref" in text


def test_negative_verification_dup_id_now_fails():
    recs = _v2_base()
    dup = dict([r for r in recs if r["record_kind"] == "verification"][0])
    dup["record_sha256"] = "7" * 64
    lines, n_bad = check([*recs, dup], v1_path=None)
    text = "\n".join(lines)
    assert n_bad >= 1
    assert "dup_vid" in text


def test_negative_verification_vs_v1_mismatch(tmp_path):
    recs = _v2_base()
    v1 = [{"record_kind": "run_meta"},  # export_from_v1 只需 message 分组
          {"record_kind": "assertion_eval", "task_id": "3", "trial": 0,
           "assertion_index": 7, "met": True, "call_id": "j1"}]
    # v2 侧 verification 只覆盖 assert-0，源有 assert-7 → locator 对账不齐
    v1f = tmp_path / "v1.jsonl"
    v1f.write_text("\n".join(json.dumps(r) for r in v1))
    lines, n_bad = check(recs, v1_path=v1f)
    text = "\n".join(lines)
    assert n_bad >= 1
    assert "mismatch" in text
