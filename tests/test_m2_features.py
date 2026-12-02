"""M2-1：7 模块骨架、B0 等价性、配置隔离与 trace 事件。"""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from tau2.agent.llm_agent import LLMAgent
from tau2.data_model.message import (
    AssistantMessage,
    MultiToolMessage,
    SystemMessage,
    ToolCall,
    ToolMessage,
    UserMessage,
)
from tau2.registry import registry

import retail_lab.agents as agents_mod
from retail_lab.agents.features import (
    FeatureConfig,
    FeatureRuntime,
    _GUARD_BLOCKED_MESSAGE,
    available_feature_groups,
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
        UserMessage.text("my email is user@example.com"),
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


LOO_GROUPS = {
    "B4_minus_dynamic_context": "dynamic_context",
    "B4_minus_skills": "skills",
}


def test_loo_groups_are_b4_minus_exactly_one_module():
    """M2-6 拆模块：两个 LOO 组 = B4 精确减一个模块，B0–B4 定义不变。"""
    b4 = load_feature_config("B4")
    b4_options = b4.to_frozen()["module_options"]
    for group, removed in LOO_GROUPS.items():
        config = load_feature_config(group)
        assert list(config.enabled) == [m for m in b4.enabled if m != removed]
        assert set(config.enabled) == set(b4.enabled) - {removed}
        assert removed not in config.enabled
        # 组级选项与 B4 完全一致：policy_guard/self_check 不被 LOO 改掉。
        assert config.to_frozen()["module_options"] == b4_options
        assert config.to_frozen()["module_options"]["policy_guard"] == {"enforce": True}
        assert config.to_frozen()["module_options"]["self_check"] == {
            "enforce": True,
            "max_feedback": 2,
        }


def test_loo_frozen_records_group_and_roundtrips():
    """frozen 必须能凭 group + enabled_modules + module_options 复现 LOO 组。"""
    groups_yaml = (REPO_ROOT / "configs/m2/groups.yaml").read_bytes()
    loo_yaml = (REPO_ROOT / "configs/m2/groups_loo.yaml").read_bytes()
    b4 = load_feature_config("B4")
    for group, removed in LOO_GROUPS.items():
        config = load_feature_config(group)
        frozen = config.to_frozen()
        assert frozen["group"] == group
        assert frozen["enabled_modules"] == list(config.enabled)
        # LOO 组声明在独立文件，因此冻结的是该文件路径与 sha；groups.yaml 不动。
        assert frozen["groups_path"] == "configs/m2/groups_loo.yaml"
        assert frozen["groups_sha256"] == hashlib.sha256(loo_yaml).hexdigest()
        assert len(frozen["groups_sha256"]) == 64
        # config_sha256 覆盖 modules/groups/skills 三个文件哈希，LOO 与 B4 不同；
        # 复现依据是 group + enabled_modules + module_options + groups_sha256。
        assert frozen["config_sha256"] != b4.to_frozen()["config_sha256"]
        expected_sha = hashlib.sha256(
            json.dumps(
                {
                    "modules_sha256": frozen["modules_sha256"],
                    "groups_sha256": frozen["groups_sha256"],
                    "skills_sha256": frozen["skills_sha256"],
                },
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        assert frozen["config_sha256"] == expected_sha
        assert hashlib.sha256(groups_yaml).hexdigest() != frozen["groups_sha256"]
        restored = FeatureConfig.from_frozen(frozen)
        assert restored.group == group
        assert restored.enabled == config.enabled
        assert restored.to_frozen()["module_options"] == frozen["module_options"]
        # 移除的模块不再生效：skills 组不再注入 SOP，另组仍注入。
        _, ctx = _prepare(
            FeatureRuntime(restored), [UserMessage.text("I want to exchange this item")]
        )
        if removed == "skills":
            assert not any(source.startswith("skill:") for source in ctx.sources)
        else:
            assert "skill:exchange-delivered" in ctx.sources


def test_available_groups_and_parser_accept_loo():
    names = available_feature_groups()
    assert names == (
        "B0",
        "B1",
        "B2",
        "B3",
        "B4",
        "B4_minus_dynamic_context",
        "B4_minus_skills",
    )
    from scripts.run_trace import build_parser

    parser = build_parser()
    for group in LOO_GROUPS:
        args = parser.parse_args(
            [
                "--exp-id",
                "x",
                "--task-ids",
                "6",
                "--agent",
                "enhanced",
                "--enhanced-group",
                group,
            ]
        )
        assert args.enhanced_group == group
    with pytest.raises(SystemExit):
        parser.parse_args(
            [
                "--exp-id",
                "x",
                "--task-ids",
                "6",
                "--agent",
                "enhanced",
                "--enhanced-group",
                "B5",
            ]
        )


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
        captured["kwargs"] = kwargs
        return AssistantMessage.text("ok")

    llm_args = {"max_tokens": 123, "temperature": 0.2}
    monkeypatch.setattr("tau2.agent.llm_agent.generate", fake_generate)
    upstream = LLMAgent(
        tools=_tools("get_order_details"),
        domain_policy=POLICY,
        llm="x",
        llm_args=llm_args,
    )
    state = upstream.get_init_state()
    upstream.generate_next_message(UserMessage.text("hello"), state)
    upstream_kwargs = captured["kwargs"]

    monkeypatch.setattr("retail_lab.agents.generate", fake_generate)
    enhanced = agents_mod.EnhancedLLMAgent(
        tools=_tools("get_order_details"),
        domain_policy=POLICY,
        llm="x",
        llm_args=llm_args,
        feature_config=load_feature_config("B0"),
    )
    state2 = enhanced.get_init_state()
    enhanced.generate_next_message(UserMessage.text("hello"), state2)
    enhanced_kwargs = captured["kwargs"]

    assert set(enhanced_kwargs) == set(upstream_kwargs)
    for key in ("model", "call_name", "max_tokens", "temperature"):
        assert enhanced_kwargs[key] == upstream_kwargs[key]
    assert [(m.role, m.content) for m in enhanced_kwargs["messages"]] == [
        (m.role, m.content) for m in upstream_kwargs["messages"]
    ]
    assert [t.name for t in enhanced_kwargs["tools"]] == [
        t.name for t in upstream_kwargs["tools"]
    ]
    b0_features = state2.messages[-1].raw_data["retail_lab_features"]
    assert b0_features["enabled_modules"] == []
    assert b0_features["addendum_sha256"] is None
    assert b0_features["addendum_chars"] == 0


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
    # 增强提示持久化在 agent state，放在本轮 user 之前；最后一条仍是 user。
    assert "<dynamic_context>" not in captured["messages"][0].content
    assert captured["messages"][-1].role == "user"
    addendum = captured["messages"][-2]
    assert addendum.role == "system"
    assert "<dynamic_context>" in addendum.content
    assert "<skills>" in addendum.content
    assert "<policy_retrieval>" in addendum.content
    # generate_next_message 最后会把 assistant 追加到 state.messages，因此
    # 一轮结束后是 [D1, user1, assistant1]；features 挂在 assistant 上。
    assert state.messages[0].role == "system"
    assert state.messages[1].role == "user"
    assert state.messages[-1].role == "assistant"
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
    assert features["addendum_sha256"] == hashlib.sha256(
        addendum.content.encode("utf-8")
    ).hexdigest()
    assert features["addendum_chars"] == len(addendum.content)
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


def test_b2_allows_write_but_b3_blocks_it():
    """B2 只提示，B3 真正拦截，且拦截语是英文、不含内部诊断串。"""
    call = ToolCall(
        id="c2", name="cancel_pending_order", arguments={"order_id": "W1234567"}
    )
    messages = _auth_messages()  # 已认证，但没有明确确认

    assistant_b2 = AssistantMessage.text("I will cancel it.", tool_calls=[call])
    runtime_b2 = _runtime("B2")
    _, ctx_b2 = _prepare(runtime_b2, messages)
    runtime_b2.post(ctx_b2, assistant_b2)
    assert assistant_b2.tool_calls == [call]

    assistant_b3 = AssistantMessage.text("I will cancel it.", tool_calls=[call])
    runtime_b3 = _runtime("B3")
    _, ctx_b3 = _prepare(runtime_b3, messages)
    event = runtime_b3.post(ctx_b3, assistant_b3)
    assert assistant_b3.tool_calls is None
    assert assistant_b3.content == _GUARD_BLOCKED_MESSAGE
    assert "身份" not in assistant_b3.content
    assert event["policy_guard"]["status"] == "violation"


def test_b4_self_check_does_not_overwrite_content():
    """B4 self_check 命中时不改用户可见内容，只把反馈留到下一轮。"""
    assistant_b4 = AssistantMessage.text("I have refunded you $99.99.")
    runtime_b4 = _runtime("B4")
    _, ctx_b4 = _prepare(runtime_b4, _auth_messages())
    event = runtime_b4.post(ctx_b4, assistant_b4)

    assert assistant_b4.content == "I have refunded you $99.99."
    assert event["self_check"]["status"] == "warn"
    assert event["self_check"]["overwritten"] is False
    assert event["self_check"]["feedback_sent"] is True
    assert "self-check" not in assistant_b4.content
    assert load_feature_config("B3").to_frozen()["module_options"]["policy_guard"][
        "enforce"
    ] is True
    assert load_feature_config("B4").to_frozen()["module_options"]["self_check"][
        "enforce"
    ] is True
    assert load_feature_config("B3").to_frozen()["module_options"]["self_check"][
        "enforce"
    ] is False


def test_negated_confirmation_is_not_confirmation():
    from retail_lab.agents.features import _has_confirmation

    assert _has_confirmation("i'm not sure") is False
    assert _has_confirmation("I'm NOT sure") is False
    assert _has_confirmation("I am Not sure") is False
    assert _has_confirmation("NEVER do that") is False
    assert _has_confirmation("that's not correct") is False
    assert _has_confirmation("no, don't do it") is False
    assert _has_confirmation("yes, please do it") is True


def test_positive_negation_idioms_still_confirm():
    from retail_lab.agents.features import _has_confirmation

    assert _has_confirmation("no problem, go ahead") is True
    assert _has_confirmation("that's not a problem, yes go") is True
    assert _has_confirmation("I don't mind, yes please") is True
    assert _has_confirmation("没问题，可以") is True


def test_state_does_not_duplicate_across_turns():
    runtime = _runtime("B3")
    messages = _auth_messages() + [UserMessage.text("yes, please do it")]
    _prepare(runtime, messages)
    first = (
        len(runtime.state["write_receipts"]),
        len(runtime.state["write_calls"]),
        len(runtime.state["tool_names"]),
    )
    _prepare(runtime, messages)
    second = (
        len(runtime.state["write_receipts"]),
        len(runtime.state["write_calls"]),
        len(runtime.state["tool_names"]),
    )
    assert second == first


def test_validation_covers_disabled_modules():
    config = load_feature_config("B0")
    module = dict(config.modules["self_check"])
    module["bad_cases"] = {"dev": ["6"], "regression": ["92"]}
    config.modules["self_check"] = module
    with pytest.raises(ValueError, match="Test/Holdout"):
        validate_feature_config(config)


def test_skills_snapshot_survives_frozen_roundtrip():
    config = load_feature_config("B1")
    frozen = config.to_frozen()
    assert frozen["skills_snapshot"]
    assert frozen["skills_text"]
    restored = FeatureConfig.from_frozen(frozen)
    assert restored.skills_snapshot == config.skills_snapshot
    runtime = FeatureRuntime(restored)
    _, ctx = _prepare(runtime, [UserMessage.text("I want to exchange this item")])
    assert "skill:exchange-delivered" in ctx.sources


def test_frozen_without_skills_snapshot_is_rejected():
    frozen = load_feature_config("B1").to_frozen()
    frozen.pop("skills_snapshot")
    with pytest.raises(ValueError, match="skills_snapshot"):
        FeatureConfig.from_frozen(frozen)


def test_frozen_skills_tampering_is_rejected():
    frozen = load_feature_config("B1").to_frozen()
    frozen["skills_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="不一致"):
        FeatureConfig.from_frozen(frozen)

    frozen = load_feature_config("B1").to_frozen()
    frozen["skills_snapshot"][0]["id"] = "tampered"
    with pytest.raises(ValueError, match="不一致"):
        FeatureConfig.from_frozen(frozen)


def test_direct_feature_config_without_snapshot_is_rejected():
    config = load_feature_config("B1")
    with pytest.raises(ValueError, match="skills_snapshot"):
        replace(config, skills_snapshot=[])


def test_system_prefix_is_stable_across_turns(monkeypatch):
    captured = []

    def fake_generate(**kwargs):
        captured.append(kwargs["messages"])
        return AssistantMessage.text("ok")

    monkeypatch.setattr("retail_lab.agents.generate", fake_generate)
    agent = agents_mod.EnhancedLLMAgent(
        tools=_tools("get_order_details"),
        domain_policy=POLICY,
        llm="x",
        feature_config=load_feature_config("B4"),
    )
    state = agent.get_init_state()
    agent.generate_next_message(UserMessage.text("first"), state)
    agent.generate_next_message(UserMessage.text("second"), state)

    assert captured[0][0].content == captured[1][0].content
    assert captured[0][0].role == "system"
    assert captured[1][-1].role == "user"
    assert "<dynamic_context>" not in captured[1][0].content
    # 第 2 次请求以上一次完整请求为前缀，缓存才能从 4,448 继续增长。
    assert captured[1][: len(captured[0])] == captured[0]
    # generate_next_message 末尾再追加 assistant：D1,user1,assistant1,D2,user2,assistant2
    assert len(state.messages) == 6
    assert [m.role for m in state.messages] == [
        "system",
        "user",
        "assistant",
        "system",
        "user",
        "assistant",
    ]


def test_cache_prefix_survives_tool_turn_and_last_message_is_tool(monkeypatch):
    captured = []

    def fake_generate(**kwargs):
        captured.append(kwargs["messages"])
        return AssistantMessage.text("ok")

    monkeypatch.setattr("retail_lab.agents.generate", fake_generate)
    agent = agents_mod.EnhancedLLMAgent(
        tools=_tools("get_order_details"),
        domain_policy=POLICY,
        llm="x",
        feature_config=load_feature_config("B4"),
    )
    state = agent.get_init_state()
    agent.generate_next_message(UserMessage.text("first"), state)
    tool_message = ToolMessage(id="t1", role="tool", content='{"ok": true}')
    agent.generate_next_message(
        MultiToolMessage(role="tool", tool_messages=[tool_message]), state
    )

    # 工具轮：上一轮完整 prompt 仍是本轮前缀；addendum 插在 tool 之前，
    # 最后一条仍是 tool，而不是 system。
    assert captured[1][: len(captured[0])] == captured[0]
    assert captured[1][-1].role == "tool"
    assert captured[1][-2].role == "system"
    assert "<dynamic_context>" in captured[1][-2].content
    assert state.messages[-3].role == "system"
    assert state.messages[-2].role == "tool"
    assert state.messages[-1].role == "assistant"


def test_persisted_addendum_is_not_read_back_as_dialogue_fact():
    runtime = _runtime("B2")
    addendum = SystemMessage(
        role="system",
        content="<dynamic_context>orders: W999999</dynamic_context>",
    )
    _, ctx = runtime.prepare(
        [addendum, UserMessage.text("hello")],
        _tools("get_order_details"),
        POLICY,
        "6",
    )
    assert "W999999" not in ctx.state["orders"]
    assert "W999999" not in runtime.state["orders"]


def test_b4_self_check_feedback_limited_then_released():
    runtime = _runtime("B4")
    msg = AssistantMessage.text("I have refunded you $99.99.")
    _, ctx = _prepare(runtime, _auth_messages())
    first = runtime.post(ctx, msg)
    assert first["self_check"]["feedback_sent"] is True

    addendum, _ = _prepare(runtime, _auth_messages())
    assert "<self_check_feedback>" in addendum

    msg2 = AssistantMessage.text("I have refunded you $88.88.")
    _, ctx2 = _prepare(runtime, _auth_messages())
    second = runtime.post(ctx2, msg2)
    assert second["self_check"]["feedback_sent"] is True

    msg3 = AssistantMessage.text("I have refunded you $77.77.")
    _, ctx3 = _prepare(runtime, _auth_messages())
    third = runtime.post(ctx3, msg3)
    assert third["self_check"]["feedback_sent"] is False
    assert third["self_check"]["released"] is True
    assert msg3.content == "I have refunded you $77.77."


def test_b4_self_check_keeps_write_call_and_trigger_words():
    runtime = _runtime("B4")
    call = ToolCall(
        id="w9",
        name="cancel_pending_order",
        arguments={"order_id": "W1234567"},
    )
    assistant = AssistantMessage.text("Done, I have canceled it.", tool_calls=[call])
    _, ctx = _prepare(runtime, _auth_messages() + [UserMessage.text("yes, please do it")])
    event = runtime.post(ctx, assistant)
    assert assistant.tool_calls == [call]
    assert assistant.content == "Done, I have canceled it."
    assert event["self_check"].get("overwritten") is False


def test_feature_event_has_modules_actions_and_triggers(monkeypatch):
    def fake_generate(**kwargs):
        return AssistantMessage.text("I have refunded you $99.99.")

    monkeypatch.setattr("retail_lab.agents.generate", fake_generate)
    agent = agents_mod.EnhancedLLMAgent(
        tools=_tools("get_order_details"),
        domain_policy=POLICY,
        llm="x",
        feature_config=load_feature_config("B4"),
    )
    state = agent.get_init_state()
    agent.generate_next_message(UserMessage.text("I want to exchange this item"), state)
    features = state.messages[-1].raw_data["retail_lab_features"]
    assert features["skills"]["matched"]
    assert features["skills"]["triggers"]
    assert features["self_check"]["issues"]
    assert features["self_check"]["issues"][0]["trigger"]


def test_find_user_id_by_name_zip_counts_as_authentication():
    runtime = _runtime("B3")
    call = ToolCall(
        id="c-auth",
        name="find_user_id_by_name_zip",
        arguments={"first_name": "Yusuf", "last_name": "Rossi", "zip": "19122"},
    )
    messages = [
        UserMessage.text("Yusuf Rossi, 19122"),
        AssistantMessage.text(None, tool_calls=[call]),
        ToolMessage(id="c-auth", role="tool", content="yusuf_rossi_9620"),
    ]
    addendum, ctx = _prepare(runtime, messages)
    assert ctx.state["auth_ok"] is True
    assert "authenticated: yes" in addendum


def test_self_check_accepts_bare_json_amount():
    runtime = _runtime("B4")
    receipt = ToolMessage(id="t2", role="tool", content='{"amount": 342.81}')
    assistant = AssistantMessage.text("Your refund is $342.81.")
    _, ctx = _prepare(runtime, _auth_messages() + [receipt])
    event = runtime.post(ctx, assistant)
    assert event["self_check"]["status"] == "pass"


def test_self_check_normalizes_thousands_separator():
    runtime = _runtime("B4")
    receipt = ToolMessage(id="t3", role="tool", content='{"amount": 1234.56}')
    assistant = AssistantMessage.text("Your refund is $1,234.56.")
    _, ctx = _prepare(runtime, _auth_messages() + [receipt])
    event = runtime.post(ctx, assistant)
    assert event["self_check"]["status"] == "pass"


def test_self_check_attempts_reset_after_pass():
    runtime = _runtime("B4")
    msg = AssistantMessage.text("I have refunded you $99.99.")
    _, ctx = _prepare(runtime, _auth_messages())
    assert runtime.post(ctx, msg)["self_check"]["feedback_sent"] is True

    good = AssistantMessage.text("I can help with that.")
    _, ctx2 = _prepare(runtime, _auth_messages())
    assert runtime.post(ctx2, good)["self_check"]["status"] == "pass"

    msg2 = AssistantMessage.text("I have refunded you $88.88.")
    _, ctx3 = _prepare(runtime, _auth_messages())
    assert runtime.post(ctx3, msg2)["self_check"]["feedback_sent"] is True


def test_self_check_number_only_warn_does_not_spend_feedback_turn():
    runtime = _runtime("B4")
    assistant = AssistantMessage.text("Your refund is $99.99.")
    _, ctx = _prepare(runtime, _auth_messages())
    event = runtime.post(ctx, assistant)
    assert event["self_check"]["status"] == "warn"
    assert event["self_check"]["feedback_required"] is False
    assert event["self_check"]["feedback_sent"] is False
    assert event["self_check"]["feedback_suppressed_reason"] == "number_is_diagnostic_only"


def test_self_check_action_claim_still_requires_receipt():
    runtime = _runtime("B4")
    assistant = AssistantMessage.text("I have refunded you $99.99.")
    _, ctx = _prepare(runtime, _auth_messages())
    event = runtime.post(ctx, assistant)
    assert event["self_check"]["feedback_required"] is True
    assert event["self_check"]["feedback_sent"] is True
