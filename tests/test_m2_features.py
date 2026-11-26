"""M2-1：7 模块骨架、B0 等价性、配置隔离与 trace 事件。"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from tau2.agent.llm_agent import LLMAgent
from tau2.data_model.message import (
    AssistantMessage,
    ToolCall,
    ToolMessage,
    UserMessage,
)
from tau2.registry import registry

import retail_lab.agents as agents_mod
from retail_lab.agents.features import (
    FeatureRuntime,
    load_feature_config,
    validate_feature_config,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
POLICY = (REPO_ROOT / "upstream/tau2-bench/data/tau2/domains/retail/policy.md").read_text(
    encoding="utf-8"
)


def _tools(*names: str):
    return [SimpleNamespace(name=name) for name in names]


def _runtime(group: str):
    return FeatureRuntime(load_feature_config(group))


def _prepare(runtime: FeatureRuntime, messages: list, tools=None, task_id="6"):
    return runtime.prepare(messages, tools or _tools("get_order_details"), POLICY, task_id)


def _auth_messages():
    call = ToolCall(id="c1", name="get_user_details", arguments={"user_id": "u1"})
    return [
        UserMessage.text("my email is a@b.com"),
        AssistantMessage.text(None, tool_calls=[call]),
        ToolMessage(id="c1", role="tool", content='{"user_id": "u1"}'),
    ]


def test_group_matrix_and_order():
    expected = {
        "B0": [],
        "B1": ["dynamic_context", "skills"],
        "B2": ["dynamic_context", "skills", "rag", "tool_routing"],
        "B3": [
            "dynamic_context",
            "skills",
            "rag",
            "tool_routing",
            "state_tracking",
            "policy_guard",
        ],
        "B4": [
            "dynamic_context",
            "skills",
            "rag",
            "tool_routing",
            "state_tracking",
            "policy_guard",
            "self_check",
        ],
    }
    for group, enabled in expected.items():
        config = load_feature_config(group)
        assert list(config.enabled) == enabled
        assert len(config.config_sha256) == 64
        assert config.to_frozen()["group"] == group


def test_config_bad_cases_are_dev_or_regression_only():
    observed = validate_feature_config(load_feature_config("B4"))
    test_ids = set(
        json.loads((REPO_ROOT / "data/splits/retail50/test.json").read_text())["task_ids"]
    )
    holdout = set(
        json.loads((REPO_ROOT / "data/splits/retail50/holdout.json").read_text())["task_ids"]
    )
    assert set(observed["dev"]).isdisjoint(test_ids | holdout)
    assert set(observed["regression"]).isdisjoint(test_ids | holdout)
    assert observed["dev"]
    assert observed["regression"]


def test_config_rejects_test_bad_case():
    config = load_feature_config("B4")
    module = dict(config.modules["dynamic_context"])
    module["bad_cases"] = {"dev": ["6"], "regression": ["92"]}
    config.modules["dynamic_context"] = module
    with pytest.raises(ValueError, match="Test/Holdout"):
        validate_feature_config(config)


def test_dynamic_context_and_state_tracking():
    runtime = _runtime("B3")
    messages = _auth_messages() + [UserMessage.text("my order is W1234567")]
    addendum, ctx = _prepare(runtime, messages)
    assert "authenticated: yes" in addendum
    assert "W1234567" in addendum
    assert "state:tracked" in ctx.sources
    assert ctx.state["auth_ok"] is True
    assert "W1234567" in ctx.state["orders"]


def test_skills_only_returns_matching_sop():
    runtime = _runtime("B1")
    _, ctx = _prepare(runtime, [UserMessage.text("I want to exchange this item")])
    assert "skill:exchange-delivered" in ctx.sources
    assert "exchange-delivered" in "\n".join(ctx.addenda)
    assert "return-delivered" not in "\n".join(ctx.addenda)


def test_rag_returns_policy_section_ids():
    runtime = _runtime("B2")
    _, ctx = _prepare(runtime, [UserMessage.text("Can I return a delivered order?")])
    assert any(source.startswith("policy:retail#") for source in ctx.sources)
    assert "policy_retrieval" in "\n".join(ctx.addenda)


def test_tool_routing_strict_filters_other_writes():
    runtime = _runtime("B2")
    runtime._modules["tool_routing"].options["strict"] = True
    tools = _tools(
        "get_order_details",
        "get_user_details",
        "exchange_delivered_order_items",
        "cancel_pending_order",
    )
    _, ctx = _prepare(runtime, [UserMessage.text("I want to exchange an item")], tools=tools)
    selected = runtime.select_tools(tools, ctx)
    names = [tool.name for tool in selected]
    assert "exchange_delivered_order_items" in names
    assert "cancel_pending_order" not in names
    assert "get_order_details" in names


def test_policy_guard_flags_write_without_auth_or_confirmation():
    runtime = _runtime("B3")
    call = ToolCall(id="w1", name="cancel_pending_order", arguments={"order_id": "W1"})
    assistant = AssistantMessage.text(None, tool_calls=[call])
    _, ctx = _prepare(runtime, [UserMessage.text("cancel my order")])
    event = runtime.post(ctx, assistant)
    rule = event["policy_guard"]
    assert rule["status"] == "violation"
    assert {item["reason"] for item in rule["violations"]} == {
        "missing_authentication",
        "missing_explicit_confirmation",
    }


def test_policy_guard_passes_with_auth_and_yes():
    runtime = _runtime("B3")
    call = ToolCall(id="w1", name="cancel_pending_order", arguments={"order_id": "W1"})
    assistant = AssistantMessage.text(None, tool_calls=[call])
    messages = _auth_messages() + [UserMessage.text("yes, please do it")]
    _, ctx = _prepare(runtime, messages)
    event = runtime.post(ctx, assistant)
    assert event["policy_guard"]["status"] == "pass"


def test_self_check_flags_unbacked_number_and_claim():
    runtime = _runtime("B4")
    assistant = AssistantMessage.text("I have refunded you $99.99.")
    _, ctx = _prepare(runtime, _auth_messages())
    event = runtime.post(ctx, assistant)
    kinds = {issue["kind"] for issue in event["self_check"]["issues"]}
    assert "unsupported_number" in kinds
    assert "claim_without_receipt" in kinds


def test_self_check_accepts_receipt_number():
    runtime = _runtime("B4")
    receipt = ToolMessage(id="t1", role="tool", content="refund amount $12.50")
    assistant = AssistantMessage.text("Your refund is $12.50.")
    _, ctx = _prepare(runtime, _auth_messages() + [receipt])
    event = runtime.post(ctx, assistant)
    assert event["self_check"]["status"] == "pass"


def test_b0_input_is_identical_to_upstream(monkeypatch):
    captured = {}

    def fake_generate(**kwargs):
        captured["messages"] = kwargs["messages"]
        captured["tools"] = kwargs["tools"]
        return AssistantMessage.text("ok")

    monkeypatch.setattr("tau2.agent.llm_agent.generate", fake_generate)
    upstream = LLMAgent(tools=_tools("get_order_details"), domain_policy=POLICY, llm="x")
    state = upstream.get_init_state()
    upstream.generate_next_message(UserMessage.text("hello"), state)
    upstream_calls = [(m.role, m.content) for m in captured["messages"]]

    monkeypatch.setattr("retail_lab.agents.generate", fake_generate)
    enhanced = agents_mod.EnhancedLLMAgent(
        tools=_tools("get_order_details"),
        domain_policy=POLICY,
        llm="x",
        feature_config=load_feature_config("B0"),
    )
    state2 = enhanced.get_init_state()
    enhanced.generate_next_message(UserMessage.text("hello"), state2)
    enhanced_calls = [(m.role, m.content) for m in captured["messages"]]
    assert enhanced_calls == upstream_calls
    assert [t.name for t in captured["tools"]] == ["get_order_details"]
    assert state2.messages[-1].raw_data["retail_lab_features"]["enabled_modules"] == []


def test_b4_attaches_modules_sources_and_self_check(monkeypatch):
    captured = {}

    def fake_generate(**kwargs):
        captured["messages"] = kwargs["messages"]
        return AssistantMessage.text("I can help with that.")

    monkeypatch.setattr("retail_lab.agents.generate", fake_generate)
    agent = agents_mod.EnhancedLLMAgent(
        tools=_tools("get_order_details"),
        domain_policy=POLICY,
        llm="x",
        feature_config=load_feature_config("B4"),
    )
    state = agent.get_init_state()
    agent.generate_next_message(UserMessage.text("I want to exchange an item"), state)
    system = captured["messages"][0].content
    assert "<dynamic_context>" in system
    assert "<skills>" in system
    assert "<policy_retrieval>" in system
    features = state.messages[-1].raw_data["retail_lab_features"]
    assert set(features["enabled_modules"]) == {
        "dynamic_context",
        "skills",
        "rag",
        "tool_routing",
        "state_tracking",
        "policy_guard",
        "self_check",
    }
    assert features["context_sources"]
    assert features["self_check"]["status"] == "pass"


def test_register_all_and_parser_accept_enhanced():
    registered = agents_mod.register_all()
    assert agents_mod.ENHANCED_AGENT_NAME in registered or registry.get_agent_factory(
        agents_mod.ENHANCED_AGENT_NAME
    )
    factory = registry.get_agent_factory(agents_mod.ENHANCED_AGENT_NAME)
    assert factory is not None

    from scripts.run_trace import build_parser

    args = build_parser().parse_args(
        ["--exp-id", "x", "--task-ids", "6", "--agent", "enhanced", "--enhanced-group", "B1"]
    )
    assert args.agent == "enhanced"
    assert args.enhanced_group == "B1"


def test_build_text_orchestrator_accepts_enhanced():
    from tau2.data_model.simulation import TextRunConfig
    from tau2.runner.build import build_text_orchestrator

    from scripts.run_trace import _load_tasks

    agents_mod.register_all()
    task = _load_tasks(["6"])[0]
    config = TextRunConfig(
        domain="retail",
        agent="enhanced",
        llm_agent="openai/global.moonshotai.kimi-k3",
        llm_user="anthropic/zai.glm-5",
        llm_args_agent={"api_base": "http://127.0.0.1:8787/v1", "max_tokens": 4096},
        llm_args_user={"api_base": "http://127.0.0.1:8787", "max_tokens": 1024},
        max_steps=200,
        max_errors=10,
        seed=20261124,
    )
    orchestrator = build_text_orchestrator(config, task, seed=20261124)
    assert isinstance(orchestrator.agent, agents_mod.EnhancedLLMAgent)
    assert orchestrator.agent.feature_config.group == "B0"


def test_message_records_include_feature_event():
    from scripts.run_trace import load_pricing, message_records

    assistant = AssistantMessage.text(
        "ok", raw_data={"retail_lab_features": {"enabled_modules": ["self_check"]}}
    )
    run = SimpleNamespace(get_messages=lambda: [assistant])
    records = message_records(
        run, task_id="6", trial=0, pricing=load_pricing(), gateway_calls=[]
    )
    assert records[0]["features"] == {"enabled_modules": ["self_check"]}


def test_confirmation_word_boundary():
    from retail_lab.agents.features import _has_confirmation

    assert _has_confirmation("yes, please do it") is True
    assert _has_confirmation("I booked a return") is False
    assert _has_confirmation("对的，换货") is True
