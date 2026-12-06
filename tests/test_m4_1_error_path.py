"""M4-1 观测层缺口修复测试：error 路径 call/result 1:1、同 id 重试配对。

零付费：monkeypatch 假模型。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import retail_lab.agents as agents_mod  # noqa: E402
from retail_lab.agents.features import load_feature_config  # noqa: E402
from check_trace_completeness import check  # noqa: E402

from tau2.data_model.message import (  # noqa: E402
    AssistantMessage,
    ToolCall,
    ToolMessage,
    UserMessage,
)

POLICY = (REPO_ROOT / "upstream/tau2-bench/data/tau2/domains/retail/policy.md"
          ).read_text(encoding="utf-8")


def _agent(monkeypatch, out_path):
    def fake(**kw):
        return AssistantMessage(role="assistant", content="ok",
                                 usage={"prompt_tokens": 1},
                                 generation_time_seconds=0.1, cost=0.0)

    monkeypatch.setattr("retail_lab.agents.generate", fake)
    a = agents_mod.EnhancedLLMAgent(
        tools=[SimpleNamespace(name="get_order_details")],
        domain_policy=POLICY, llm="fake/model", llm_args={"max_tokens": 64},
        feature_config=load_feature_config("B0"))
    a.task_id = "0"
    return a


def _emit_calls(agent, calls, step_msgs=None):
    """直接调 emitter 的 occurrence 路径（绕过 generate 验证配对语义）。"""
    from retail_lab.agents.online_trace import OnlineTraceV2

    e = agent._v2_emitter
    for c in calls:
        e._emit_call_event(c)
    for m in (step_msgs or []):
        e._emit_result_event(m)
    return e


def test_error_path_call_result_one_to_one(monkeypatch, tmp_path):
    """error 路径：call/result 1:1、result 侧带 error 语义字段。"""
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(tmp_path / "v2.jsonl"))
    a = _agent(monkeypatch, tmp_path)
    state = a.get_init_state()
    a.generate_next_message(UserMessage(role="user", content="hi"), state)
    tc = ToolCall(id="c1", name="get_order_details",
                  arguments={"order_id": "#O"}, requestor="assistant")
    err = ToolMessage(id="c1", role="tool", content="Error: boom", error=True)
    _emit_calls(a, [tc], [err])
    recs = [json.loads(l) for l in (tmp_path / "v2.jsonl").read_text().splitlines()]
    tes = [r for r in recs if r["record_kind"] == "tool_event"]
    assert len(tes) == 2
    assert tes[0]["call_id"] == "c1" and tes[1]["call_id"] == "c1"  # 1:1
    assert tes[1]["error"] == {"is_error": True}
    lines, nbad = check(recs, v1_path=None, v2_online_only=True)
    assert nbad == 0  # INCONSISTENT 消除


def test_same_call_id_retry_pairs_fifo(monkeypatch, tmp_path):
    """真实模型复用同一 call id 重试（批 2 实证场景）：
    复用 id 规范化为 <cid>#N，result FIFO 配对，1:1 恒成立。"""
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(tmp_path / "v2.jsonl"))
    a = _agent(monkeypatch, tmp_path)
    state = a.get_init_state()
    a.generate_next_message(UserMessage(role="user", content="hi"), state)
    c = SimpleNamespace(id="c1", name="get_order_details",
                        arguments={"order_id": "#O"})
    err = ToolMessage(id="c1", role="tool", content="Error: x", error=True)
    ok = ToolMessage(id="c1", role="tool", content='{"done": 1}', error=False)
    _emit_calls(a, [c, c], [err, ok])  # 同 id 两次调用，两个回包
    recs = [json.loads(l) for l in (tmp_path / "v2.jsonl").read_text().splitlines()]
    tes = [r for r in recs if r["record_kind"] == "tool_event"]
    ids = [r["call_id"] for r in tes]
    # 两个 call（c1 与 c1#2）与两个 result 按 FIFO 配对
    assert ids == ["c1", "c1#2", "c1", "c1#2"]
    assert all(r["original_call_id"] == "c1" for r in tes)
    errs = [r for r in tes if r.get("error")]
    assert errs and errs[0]["error"] == {"is_error": True}
    lines, nbad = check(recs, v1_path=None, v2_online_only=True)
    assert nbad == 0, lines  # 无 dup / 无 unmatched / 无 orphan


def test_orphan_result_still_flagged(monkeypatch, tmp_path):
    """orphan result（无 call 对应）仍被判据抓出——修复不得放过真缺陷。"""
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(tmp_path / "v2.jsonl"))
    a = _agent(monkeypatch, tmp_path)
    state = a.get_init_state()
    a.generate_next_message(UserMessage(role="user", content="hi"), state)
    orphan = ToolMessage(id="zz", role="tool", content="phantom", error=False)
    _emit_calls(a, [], [orphan])
    recs = [json.loads(l) for l in (tmp_path / "v2.jsonl").read_text().splitlines()]
    lines, nbad = check(recs, v1_path=None, v2_online_only=True)
    assert nbad >= 1  # orphan 仍是 INCONSISTENT（负向保护）


def test_multi_tool_message_with_error_all_emitted(monkeypatch, tmp_path):
    """MultiToolMessage 混合 error：全部 result 侧落盘、error 语义不丢。"""
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(tmp_path / "v2.jsonl"))
    a = _agent(monkeypatch, tmp_path)
    state = a.get_init_state()
    a.generate_next_message(UserMessage(role="user", content="hi"), state)
    c1 = SimpleNamespace(id="a", name="get_order_details", arguments={})
    c2 = SimpleNamespace(id="b", name="get_product_details", arguments={})
    r1 = ToolMessage(id="a", role="tool", content="ok", error=False)
    r2 = ToolMessage(id="b", role="tool", content="Error: bad", error=True)
    _emit_calls(a, [c1, c2], [r1, r2])
    recs = [json.loads(l) for l in (tmp_path / "v2.jsonl").read_text().splitlines()]
    tes = [r for r in recs if r["record_kind"] == "tool_event"]
    assert len(tes) == 4  # 2 call + 2 result
    assert any(r.get("error") == {"is_error": True} for r in tes)
    lines, nbad = check(recs, v1_path=None, v2_online_only=True)
    assert nbad == 0
