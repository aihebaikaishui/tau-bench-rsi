"""M3 G3：C1 中性 core 单测（零模型、零付费）。

覆盖（Chief m00692 要求 ①–⑤）：
① B4 配置 7 模块全启用；
② 核心/消息/工具视图不依赖 tau2（import 检查）；
③ tool call 构造带 _context 或 env 路由；
④ policy_guard/self_check 调用点与 B4（τ² 侧）逐字段一致；
⑤ 模块开关 B1/B2/B3/B4 与 groups.yaml 一致。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from tau2.data_model.message import (
    AssistantMessage,
    ToolCall,
    ToolMessage,
    UserMessage,
)

from retail_lab.agents.features import (
    FeatureRuntime,
    _GUARD_BLOCKED_MESSAGE,
    load_feature_config,
)
from retail_lab.dsh_core import (
    AUTH_TOOLS,
    DshRuntime,
    MODULE_ORDER,
    WRITE_TOOLS,
    MessageView,
    ToolCallView,
    build_tool_call_requests,
    collect_state,
    policy_guard_decide,
    select_tool_names,
    self_check_decide,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
POLICY = (
    REPO_ROOT / "upstream/tau2-bench/data/tau2/domains/retail/policy.md"
).read_text(encoding="utf-8")

USER_TEXT = (
    "I want to exchange the item in order W1234567, my email is user@example.com, "
    "yes, please proceed"
)


def _views() -> list[MessageView]:
    return [
        MessageView(role="user", content=USER_TEXT),
        MessageView(
            role="assistant",
            tool_calls=(
                ToolCallView(
                    id="c1", name="get_user_details", arguments={"user_id": "u1"}
                ),
            ),
        ),
        MessageView(
            role="tool", content='{"user_id": "u1"}', tool_call_id="c1"
        ),
    ]


def _tau_messages() -> list:
    call = ToolCall(id="c1", name="get_user_details", arguments={"user_id": "u1"})
    return [
        UserMessage.text(USER_TEXT),
        AssistantMessage.text(None, tool_calls=[call]),
        ToolMessage(id="c1", role="tool", content='{"user_id": "u1"}'),
    ]


# ① B4 配置 7 模块全启用 -----------------------------------------------------


def test_core_b4_loads_all_seven_modules():
    runtime = DshRuntime(load_feature_config("B4"))
    assert set(runtime.config.enabled) == set(MODULE_ORDER)
    assert len(runtime.config.enabled) == 7
    # B4 group_options 生效：guard/self_check enforce 全开
    assert runtime._module_options("policy_guard")["enforce"] is True
    assert runtime._module_options("self_check")["enforce"] is True
    assert runtime._module_options("self_check")["max_feedback"] == 2


# ② 核心/视图不依赖 tau2 -----------------------------------------------------


def test_core_does_not_import_tau2():
    src = (REPO_ROOT / "src/retail_lab/dsh_core.py").read_text(encoding="utf-8")
    for line in src.splitlines():
        code = line.split("#", 1)[0].strip()
        if code.startswith(("from ", "import ")):
            assert "tau2" not in code, code


def test_core_source_has_no_tau2_import_via_ast():
    import ast

    tree = ast.parse((REPO_ROOT / "src/retail_lab/dsh_core.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(a.name.split(".")[0] != "tau2" for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] != "tau2"


def test_core_module_imports_without_tau2_available():
    """隔离环境导入 dsh_core：sys.modules 抽掉 tau2 后仍可加载核心判定。"""
    code = (
        "import sys\n"
        "for name in [m for m in sys.modules if m.startswith('tau2')]:\n"
        "    del sys.modules[name]\n"
        "sys.modules['tau2'] = None\n"  # import tau2 会直接失败
        "from retail_lab.dsh_core import policy_guard_decide, _empty_state\n"
        "r = policy_guard_decide((), _empty_state())\n"
        "assert r['status'] == 'pass'\n"
        "print('ok')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, cwd=REPO_ROOT
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "ok"


# ④ 与 B4（τ² 侧）逐字段 parity ----------------------------------------------


def test_core_prepare_output_matches_tau2_runtime():
    tau_rt = FeatureRuntime(load_feature_config("B4"))
    core = DshRuntime(load_feature_config("B4"))
    a1, c1 = tau_rt.prepare(_tau_messages(), [], POLICY, "6")
    a2, c2 = core.prepare(_views(), POLICY, "6")
    assert a1 == a2
    assert c1.sources == c2["sources"]
    assert c1.addendum_sha256 == c2["addendum_sha256"]
    assert c1.addendum_chars == c2["addendum_chars"]
    assert c1.state["auth_ok"] == c2["state"]["auth_ok"]
    assert c1.state["confirmed"] == c2["state"]["confirmed"]
    assert c1.state["orders"] == c2["state"]["orders"]
    assert c1.state["last_user_text"] == c2["state"]["last_user_text"]
    assert c1.results.get("intent") == c2["results"].get("intent")


def test_policy_guard_matches_tau2():
    """未认证写调用：核心判定与 τ² 侧一致；enforce 决定由返回值表达。"""
    import copy

    tau_rt = FeatureRuntime(load_feature_config("B4"))
    core = DshRuntime(load_feature_config("B4"))
    msgs = [UserMessage.text("cancel my order W1234567")]
    views = [MessageView(role="user", content="cancel my order W1234567")]
    _, c1 = tau_rt.prepare(msgs, [], POLICY, "6")
    _, c2 = core.prepare(views, POLICY, "6")
    call = ToolCall(id="w1", name="cancel_pending_order", arguments={"order_id": "W1234567", "reason": "x"})
    assistant = AssistantMessage.text(None, tool_calls=[call])
    assistant_copy = copy.deepcopy(assistant)
    tau_result = tau_rt._modules["policy_guard"].post(c1, assistant)
    core_result = policy_guard_decide(
        (ToolCallView(id="w1", name="cancel_pending_order",
                      arguments={"order_id": "W1234567", "reason": "x"}),),
        c2["state"],
        {"enforce": True},
    )
    assert tau_result["status"] == core_result["status"] == "violation"
    assert tau_result["violations"] == core_result["violations"]
    assert tau_result["enforced"] == core_result["enforced"] is True
    # τ² 侧副作应：全拦时 content 换成兜底句；核心用 fallback_text 表达
    assert assistant.tool_calls is None
    assert assistant.content == _GUARD_BLOCKED_MESSAGE
    assert core_result["kept_call_ids"] == []
    assert core_result["fallback_text"] == _GUARD_BLOCKED_MESSAGE
    assert assistant_copy.tool_calls[0].name == "cancel_pending_order"


def test_self_check_feedback_matches_tau2():
    """claim_without_receipt 反馈路径与 τ² 侧一致（含 max_feedback 计数）。"""
    msgs = [UserMessage.text("cancel my order W1234567, ok")]
    views = [MessageView(role="user", content="cancel my order W1234567, ok")]
    tau_rt = FeatureRuntime(load_feature_config("B4"))
    core = DshRuntime(load_feature_config("B4"))
    _, c1 = tau_rt.prepare(msgs, [], POLICY, "6")
    _, c2 = core.prepare(views, POLICY, "6")

    def tau_assistant():
        return AssistantMessage.text("Your order has been cancelled.")

    def core_assistant():
        return MessageView(role="assistant", content="Your order has been cancelled.")

    # τ² 侧第一次 warn
    e1_tau = tau_rt.post(c1, tau_assistant())
    e1_core = core.post(c2, core_assistant())
    pg_tau = e1_tau["self_check"]
    pg_core = e1_core["self_check"]
    assert pg_tau["status"] == pg_core["status"] == "warn"
    assert pg_tau["issues"] == pg_core["issues"]
    assert pg_tau["feedback_sent"] == pg_core["feedback_sent"] is True
    assert tau_rt._self_check_feedback == core._self_check_feedback
    # 第二次、第三次：达到 max_feedback=2 后 released
    _, c1b = tau_rt.prepare(msgs, [], POLICY, "6")
    _, c2b = core.prepare(views, POLICY, "6")
    e2_tau = tau_rt.post(c1b, tau_assistant())
    e2_core = core.post(c2b, core_assistant())
    assert e2_tau["self_check"]["feedback_sent"] == e2_core["self_check"]["feedback_sent"]
    _, c1c = tau_rt.prepare(msgs, [], POLICY, "6")
    _, c2c = core.prepare(views, POLICY, "6")
    e3_tau = tau_rt.post(c1c, tau_assistant())
    e3_core = core.post(c2c, core_assistant())
    assert e3_tau["self_check"]["released"] == e3_core["self_check"]["released"] is True


def test_event_fields_match_tau2():
    tau_rt = FeatureRuntime(load_feature_config("B4"))
    core = DshRuntime(load_feature_config("B4"))
    msgs, views = _tau_messages(), _views()
    _, c1 = tau_rt.prepare(msgs, [], POLICY, "6")
    _, c2 = core.prepare(views, POLICY, "6")
    tau_event = tau_rt.post(c1, AssistantMessage.text("ok"))
    core_event = core.post(c2, MessageView(role="assistant", content="ok"))
    assert tau_event["enabled_modules"] == core_event["enabled_modules"]
    assert tau_event["context_sources"] == core_event["context_sources"]
    assert tau_event["addendum_sha256"] == core_event["addendum_sha256"]
    assert tau_event["addendum_chars"] == core_event["addendum_chars"]
    assert tau_event["tool_routing"] == core_event["tool_routing"]
    assert tau_event["skills"] == core_event["skills"]
    assert tau_event["state_tracking"] == core_event["state_tracking"]
    assert tau_event["policy_guard"]["status"] == core_event["policy_guard"]["status"]


def test_tool_routing_names_match_tau2():
    tau_rt = FeatureRuntime(load_feature_config("B4"))
    core = DshRuntime(load_feature_config("B4"))
    names = ["get_order_details", "cancel_pending_order", "exchange_delivered_order_items"]
    views = [MessageView(role="user", content="I want to exchange it")]
    _, c2 = core.prepare(views, POLICY, "6")
    # τ² 侧：strict 走模块自身 options（results["strict"] 只是事件记录）
    routing = tau_rt._modules["tool_routing"]
    routing.options["strict"] = True
    import retail_lab.agents.features as f

    ctx = f.FeatureContext(
        config=core.config,
        messages=[],
        tools=[],
        domain_policy=POLICY,
        task_id="6",
        state=dict(c2["state"]),
    )
    ctx.results = dict(c2["results"])
    kept_tau = routing.select_tools(
        [type("T", (), {"name": n})() for n in names], ctx
    )
    kept_core = select_tool_names(
        names, {"strict": True, "intent": c2["results"]["intent"]}
    )
    assert [t.name for t in kept_tau] == kept_core
    # 交换意图：写工具只留 exchange，cancel 被裁掉
    assert kept_core == ["get_order_details", "exchange_delivered_order_items"]


# ③ tool call 请求构造与路由 ---------------------------------------------------


def test_tool_call_request_includes_context():
    calls = [ToolCallView(id="w1", name="cancel_pending_order", arguments={"order_id": "W1"})]
    reqs = build_tool_call_requests(calls, call_context={"task_id": "3", "trial": 1})
    assert reqs == [
        {
            "name": "cancel_pending_order",
            "arguments": {"order_id": "W1", "_context": {"task_id": "3", "trial": 1}},
        }
    ]


def test_tool_call_request_env_routing_omits_context():
    """env 路由（RETAIL_MCP_TASK）时请求体不带 _context（§9.2 B 通道）。"""
    calls = [ToolCallView(id="w1", name="get_order_details", arguments={"order_id": "W1"})]
    reqs = build_tool_call_requests(calls, env_context={"task_id": "0", "trial": 0})
    assert reqs == [{"name": "get_order_details", "arguments": {"order_id": "W1"}}]


# ⑤ 模块开关矩阵与 groups.yaml 一致 --------------------------------------------


@pytest.mark.parametrize("group", ["B1", "B2", "B3", "B4"])
def test_core_group_switches_match_groups_yaml(group):
    cfg = load_feature_config(group)
    runtime = DshRuntime(cfg)
    doc = __import__("yaml").safe_load(
        (REPO_ROOT / "configs/m2/groups.yaml").read_text(encoding="utf-8")
    )
    yaml_enabled = set(doc["groups"][group])
    assert set(runtime.config.enabled) == yaml_enabled
    assert set(runtime.config.enabled) <= set(MODULE_ORDER)
    # 开关语义在核心生效：未启用模块不进 prepare/post
    addendum, ctx = runtime.prepare(_views(), POLICY, "6")
    assert set(ctx["results"]) <= {"skills", "intent", "strict"}


# -- 复核 60 MAJOR C1-1：guard→self_check 顺序契约 ---------------------------


def _mixed_batch_case():
    """Reviewer 混合批次探针场景：写+读、claim、未确认。"""
    user = UserMessage.text("cancel my order W1234567")
    view = MessageView(role="user", content="cancel my order W1234567")
    write = ToolCall(
        id="w1",
        name="cancel_pending_order",
        arguments={"order_id": "W1234567", "reason": "x"},
    )
    read = ToolCall(id="r1", name="get_order_details", arguments={"order_id": "W1234567"})
    assistant = AssistantMessage.text(
        "Your order has been cancelled.", tool_calls=[write, read]
    )
    assistant_view = MessageView(
        role="assistant",
        content="Your order has been cancelled.",
        tool_calls=(
            ToolCallView(id="w1", name="cancel_pending_order",
                         arguments={"order_id": "W1234567", "reason": "x"}),
            ToolCallView(id="r1", name="get_order_details",
                         arguments={"order_id": "W1234567"}),
        ),
    )
    return user, view, assistant, assistant_view


def test_post_guard_then_self_check_matches_tau2():
    """C1-1：guard 拦截后 self_check 事件与 τ² 逐字段相等（τ² 为 oracle）。"""
    user, view, assistant, assistant_view = _mixed_batch_case()
    tau_rt = FeatureRuntime(load_feature_config("B4"))
    core = DshRuntime(load_feature_config("B4"))
    _, c1 = tau_rt.prepare([user], [], POLICY, "6")
    _, c2 = core.prepare([view], POLICY, "6")
    tau_event = tau_rt.post(c1, assistant)
    core_event = core.post(c2, assistant_view)
    # guard：判定与决定一致（τ² 已原地清理，kept 在 assistant.tool_calls 上）
    pg_tau, pg_core = tau_event["policy_guard"], core_event["policy_guard"]
    assert pg_tau["status"] == pg_core["status"] == "violation"
    assert pg_tau["violations"] == pg_core["violations"]
    assert pg_tau["enforced"] == pg_core["enforced"] is True
    assert pg_core["kept_call_ids"] == ["r1"]
    assert pg_core["fallback_text"] is None  # 保留了合法读调用
    # τ² 侧 assistant 被原地清理：只剩读调用
    assert [c.id for c in (assistant.tool_calls or [])] == ["r1"]
    # self_check：修复前 C1 报 pass（原始列表里有写调用），修复后与 τ² 一致
    sc_tau, sc_core = tau_event["self_check"], core_event["self_check"]
    assert sc_tau["status"] == sc_core["status"] == "warn"
    assert sc_tau["issues"] == sc_core["issues"]
    assert sc_tau["feedback_sent"] == sc_core["feedback_sent"] is True
    assert sc_tau["feedback_required"] == sc_core["feedback_required"]
    # 输入视图未被变异（frozen；驱动按 kept_call_ids 写回）
    assert len(assistant_view.tool_calls) == 2


def test_guard_blocked_then_self_check_event_fields():
    """全拦场景：fallback 换 content 后 self_check 仍与 τ² 一致（C1-3 补全
    guard 事件字段逐项比对）。"""
    user = UserMessage.text("cancel my order W1234567, yes")
    view = MessageView(role="user", content="cancel my order W1234567, yes")
    write = ToolCall(id="w1", name="cancel_pending_order",
                     arguments={"order_id": "W1234567", "reason": "x"})
    tau_rt = FeatureRuntime(load_feature_config("B4"))
    core = DshRuntime(load_feature_config("B4"))
    _, c1 = tau_rt.prepare([user], [], POLICY, "6")
    _, c2 = core.prepare([view], POLICY, "6")
    assistant = AssistantMessage.text("cancelling now", tool_calls=[write])
    assistant_view = MessageView(
        role="assistant",
        content="cancelling now",
        tool_calls=(ToolCallView(id="w1", name="cancel_pending_order",
                                  arguments={"order_id": "W1234567", "reason": "x"}),),
    )
    tau_event = tau_rt.post(c1, assistant)
    core_event = core.post(c2, assistant_view)
    pg_tau, pg_core = tau_event["policy_guard"], core_event["policy_guard"]
    # C1-3：guard 事件全部字段逐项比对
    for key in ("status", "violations", "enforced"):
        assert pg_tau[key] == pg_core[key], key
    assert pg_core["kept_call_ids"] == []
    assert pg_core["fallback_text"] == _GUARD_BLOCKED_MESSAGE
    assert assistant.content == _GUARD_BLOCKED_MESSAGE  # τ² 侧原地换
    # self_check 看到 fallback 文本（τ² 同序同输入）
    assert tau_event["self_check"] == {
        k: v for k, v in core_event["self_check"].items()
    }, "self_check 全字段"
    assert core_event["self_check"]["status"] == "pass"
    assert core_event["self_check"]["feedback_sent"] is False
