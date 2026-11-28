"""M3-1 bridge 单测 + ADR-0020 负向测试 ①–⑤（零成本，不调模型）。

对应 docs/DESIGN.md §9.1.3 与 ADR-0020 负向测试清单：
① 同一业务写操作只产生 1 次 DB 变更（fake executor 对比单执行者基线）；
② DSH 只能看到 Retail MCP 工具，尝试读 data/、shell、file 必须失败并留证据；
③ agent 试图直接调用环境函数被拒（协议无方法通道 + 保留名拒绝）；
④ 两个 Runtime 的 trace 能按 task/trial 对齐，且不重复计费（写计数口径）；
⑤ 方案 B 断言降为单测/静态断言：不实测 DSH 不执行路径。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from retail_lab.mcp_bridge import RetailBridge, handle_request
from retail_lab.mcp_bridge.server import (
    BridgeProtocolError,
    _is_forbidden_name,
    db_canonical_sha256,
)


@pytest.fixture(scope="module")
def bridge() -> RetailBridge:
    return RetailBridge()


# -- 基础：白名单与 schema -----------------------------------------------


def test_tools_list_matches_upstream_retail_tools(bridge):
    tools = bridge.list_tools()
    names = {t["name"] for t in tools}
    # 上游 16 个 retail 工具（environment.get_tools() 实测）
    assert len(tools) == 16
    assert {"get_user_details", "cancel_pending_order", "calculate"} <= names
    assert all("inputSchema" in t for t in tools)
    # 白名单只有 retail 工具：没有任何 shell/file 通道
    assert not any("/" in n or "\\" in n for n in names)


def test_mutating_classification_matches_upstream(bridge):
    mutating = {t["name"] for t in bridge.list_tools() if t["mutates_state"]}
    assert mutating == {
        "cancel_pending_order",
        "exchange_delivered_order_items",
        "modify_pending_order_address",
        "modify_pending_order_items",
        "modify_pending_order_payment",
        "modify_user_address",
        "return_delivered_order_items",
    }


# -- 负向测试 ②：读 data/、shell、file 必须失败并留证据 -------------------


def test_negative_2_forbidden_names_fail_with_evidence(bridge):
    for name in [
        "read_file",
        "shell",
        "bash",
        "system",
        "exec",
        "list_directory",
        "../data/retail/database.json",
        "data/retail/database.json",
        "/etc/passwd",
        "C:\\x",
        ".env",
        "set_state",  # 同时覆盖 ③ 的保留名
    ]:
        before = len(bridge.denied)
        out = bridge.call_tool(name, {}, task_id="3", trial=0)
        assert out["ok"] is False
        assert "not allowed" in out["error"] or "unknown" in out["error"]
        # 留证据：本次调用恰好新增一条 denied，且 name/reason 匹配（复核 54-4）
        assert len(bridge.denied) == before + 1
        rec = bridge.denied[-1]
        assert rec.name == name
        assert rec.reason in (
            "forbidden_name: 白名单外/疑似 shell/file 通道",
            "unknown_tool: 不在 retail 白名单",
        )
        assert rec.arguments_sha256  # 32+ hex
    # trace 记录可序列化且 kind 正确
    kinds = [r["record_kind"] for r in bridge.trace_records()]
    assert "mcp_denied_call" in kinds


def test_forbidden_name_classifier():
    assert _is_forbidden_name("get_user_details") is False
    assert _is_forbidden_name("shell")
    assert _is_forbidden_name("a/b")
    assert _is_forbidden_name("")


# -- 负向测试 ③：直调环境函数被拒 ----------------------------------------


def test_negative_3_no_method_channel_in_protocol(bridge):
    # MCP 协议层：只有标准方法 + tools/*，set_state 等不是合法 method
    with pytest.raises(BridgeProtocolError):
        handle_request(bridge, "environment/set_state", {"x": 1})
    with pytest.raises(BridgeProtocolError):
        handle_request(bridge, "db/make_tool_call", {"x": 1})


def test_negative_3_environment_methods_not_in_whitelist(bridge):
    # 工具名层：即便伪装成 tools/call 的 name 也过不了白名单
    for name in ("set_state", "make_tool_call", "sync_tools", "get_db_hash"):
        out = bridge.call_tool(name, {}, task_id="3", trial=0)
        assert out["ok"] is False
        assert "not allowed" in out["error"]


# -- 负向测试 ①：同一业务写操作只产生 1 次 DB 变更 -------------------------


def test_negative_1_single_write_per_call(tmp_path):
    """fake executor（单测内模拟 DSH 侧）：一次工具调用 → 恰一次 DB 变更。

    对比方式：调用前/后各取 db_sha256；调一次写工具，哈希恰好变化一次；
    再对同一工具重复「读」调用，哈希不变。
    """
    b = RetailBridge()
    before = b.db_sha256("3", 0)
    uid = next(iter(b.env_for("3", 0).tools.db.model_dump()["users"].keys()))
    out = b.call_tool(
        "modify_user_address",
        {
            "user_id": uid,
            "address1": "1 A St",
            "address2": "",
            "city": "X",
            "state": "CA",
            "country": "USA",
            "zip": "00000",
        },
        task_id="3",
        trial=0,
    )
    assert out["ok"] is True
    after = b.db_sha256("3", 0)
    assert before != after, "写调用必须恰好产生一次 DB 变更"
    # 读调用不改变哈希
    b.call_tool("get_user_details", {"user_id": uid}, task_id="3", trial=0)
    assert b.db_sha256("3", 0) == after
    # 写计数口径：恰 1 次成功写
    assert b.write_count("3", 0) == 1


def test_negative_1_per_task_db_routing_isolation():
    """per-task 路由：task A 的写不会泄漏到 task B（上游 deep-copy 语义）。"""
    b = RetailBridge()
    uid = next(iter(b.env_for("3", 0).tools.db.model_dump()["users"].keys()))
    before_other = b.db_sha256("46", 0)
    b.call_tool(
        "modify_user_address",
        {
            "user_id": uid,
            "address1": "2 B St",
            "address2": "",
            "city": "Y",
            "state": "NY",
            "country": "USA",
            "zip": "11111",
        },
        task_id="3",
        trial=0,
    )
    assert b.db_sha256("46", 0) == before_other, "task 之间不得串写"
    # 同 task 不同 trial 也隔离
    assert b.db_sha256("3", 1) == before_other or b.db_sha256("3", 1) != b.db_sha256("3", 0)
    b2 = b.db_sha256("3", 1)
    # trial=1 与 trial=0 是独立 env：写 3/0 不影响 3/1 的原始库（两者都是 fresh load）
    fresh = RetailBridge()
    assert b2 == fresh.db_sha256("3", 1)


# -- 负向测试 ④：trace 按 task/trial 对齐、不重复计费 ----------------------


def test_negative_4_trace_alignment_and_no_double_billing():
    b = RetailBridge()
    uid = next(iter(b.env_for("3", 0).tools.db.model_dump()["users"].keys()))
    b.call_tool("get_user_details", {"user_id": uid}, task_id="3", trial=0)
    b.call_tool(
        "modify_user_address",
        {
            "user_id": uid,
            "address1": "3 C St",
            "address2": "",
            "city": "Z",
            "state": "WA",
            "country": "USA",
            "zip": "22222",
        },
        task_id="3",
        trial=0,
    )
    b.call_tool("get_user_details", {"user_id": uid}, task_id="46", trial=0)
    recs = [r for r in b.trace_records() if r["record_kind"] == "mcp_tool_call"]
    # 每条记录都有 task_id/trial/call_seq：可对齐
    assert [(r["task_id"], r["trial"]) for r in recs] == [
        ("3", 0),
        ("3", 0),
        ("46", 0),
    ]
    assert [r["call_seq"] for r in recs] == [0, 1, 2]
    # 计费/写计数按 (task,trial) 分桶：46 上没有任何写
    assert b.write_count("3", 0) == 1
    assert b.write_count("46", 0) == 0


# -- 负向测试 ⑤：方案 B 断言降为静态断言 ----------------------------------


def test_negative_5_plan_b_static_assertion():
    """方案 B（DSH 只决策不执行）不是默认路线：静态断言即可。

    ADR-0020：DSH 侧 executor 若不执行，不得把 tool-call 当成已执行回填。
    本仓库不实现 DSH 侧 executor（属 DSH runtime），能做的静态断言是：
    bridge 的每条工具调用都真实经过 Environment.get_response（即由 τ² 侧
    单执行者执行），且 executed 记录只append一次 —— 不存在「未执行但
    记为已执行」的路径：call_tool 只有执行成功/失败两种记录，均带
    mutates_state 标志，供上层识别未执行的写（ok=False 不计入 write_count）。
    """
    b = RetailBridge()
    # 非法参数 → 上游转 error=True → ok=False → 不计写
    out = b.call_tool("cancel_pending_order", {"order_id": "nope"}, task_id="3", trial=0)
    assert out["ok"] is False  # 上游错误，未落库
    assert b.write_count("3", 0) == 0
    recs = [r for r in b.trace_records() if r["record_kind"] == "mcp_tool_call"]
    assert len(recs) == 1 and recs[0]["ok"] is False and recs[0]["mutates_state"] is True


# -- MCP 协议层（DSH 侧适配） ----------------------------------------------


def test_mcp_initialize_and_tools_list():
    b = RetailBridge()
    info = handle_request(b, "initialize", {})
    assert info["serverInfo"]["name"] == "retail-tau2-bridge"
    listing = handle_request(b, "tools/list", {})
    assert len(listing["tools"]) == 16


def test_mcp_tools_call_requires_task_routing():
    b = RetailBridge()
    out = handle_request(
        b, "tools/call", {"name": "get_user_details", "arguments": {"user_id": "noah_brown_6181"}}
    )
    assert out["ok"] is False and "task routing" in out["error"]


def test_mcp_unknown_task_id_rejected():
    b = RetailBridge()
    out = handle_request(
        b,
        "tools/call",
        {
            "name": "get_user_details",
            "arguments": {"user_id": "noah_brown_6181"},
            "_context": {"task_id": "not-a-task", "trial": 0},
        },
    )
    assert out["ok"] is False and "route error" in out["error"]


def test_stdio_serve_end_to_end(tmp_path):
    """模拟 DSH 客户端经 stdio 走完整握手 + 一次调用。"""
    from retail_lab.mcp_bridge.__main__ import serve

    uid_env = RetailBridge()
    uid = next(iter(uid_env.env_for("3", 0).tools.db.model_dump()["users"].keys()))
    lines_in = [
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "get_user_details",
                    "arguments": {"user_id": uid},
                    "_context": {"task_id": "3", "trial": 0},
                },
            }
        ),
    ]
    import io

    out = io.StringIO()
    serve(io.StringIO("\n".join(lines_in) + "\n"), out)
    responses = [json.loads(x) for x in out.getvalue().strip().splitlines()]
    assert len(responses) == 3  # notification 不回包
    assert responses[0]["result"]["serverInfo"]["name"] == "retail-tau2-bridge"
    assert len(responses[1]["result"]["tools"]) == 16
    # 对外形状按 MCP 规范 CallToolResult（阻塞 #2 修复）
    r = responses[2]["result"]
    assert isinstance(r["content"], list) and r["content"][0]["type"] == "text"
    assert "user_id" in r["content"][0]["text"]
    assert r["isError"] is False
    assert r["structuredContent"]["ok"] is True


# -- db_canonical_sha256 与 run_trace 同构 ---------------------------------


def test_db_canonical_sha256_stable_under_key_order():
    a = {"users": {"u": {"zip": "00001", "city": "X"}}, "orders": []}
    b_json = {"orders": [], "users": {"u": {"city": "X", "zip": "00001"}}}
    assert db_canonical_sha256(a) == db_canonical_sha256(b_json)
    c = {"users": {"u": {"zip": "00002", "city": "X"}}, "orders": []}
    assert db_canonical_sha256(a) != db_canonical_sha256(c)


def test_db_canonical_sha256_parity_with_run_trace():
    """复核 54-1：同一 DB dump，bridge 与 run_trace 两条口径必须相等。"""
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "scripts" / "run_trace.py"
    spec = importlib.util.spec_from_file_location("run_trace_under_test", path)
    rt_mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(rt_mod)

    env = RetailBridge().env_for("3", 0)
    dump = env.tools.db.model_dump()
    run_trace_sha = rt_mod.sha256_canonical(rt_mod._db_canon(dump))
    bridge_sha = db_canonical_sha256(dump)
    assert bridge_sha == run_trace_sha


def test_tools_call_missing_trial_rejected(bridge):
    """复核 54-2：trial 缺失与 task_id 缺失同等拒绝并留 denied 台账。"""
    before = len(bridge.denied)
    out = handle_request(
        b := bridge,
        "tools/call",
        {
            "name": "get_user_details",
            "arguments": {"user_id": "noah_brown_6181"},
            "_context": {"task_id": "3"},  # 缺 trial
        },
    )
    assert out["ok"] is False and "task routing" in out["error"]
    assert len(bridge.denied) == before + 1
    assert "缺 _context.task_id 或 _context.trial" in bridge.denied[-1].reason


# -- M3-2 路由修复：双通道路由 + 冲突即拒 + route_source 审计 ---------------


def test_arguments_context_routes_call(bridge):
    """A①：DSH 只发 {name, arguments}，arguments._context 必须能路由。"""
    before = len(bridge.calls)
    out = handle_request(
        bridge,
        "tools/call",
        {
            "name": "get_user_details",
            "arguments": {"user_id": "noah_brown_6181", "_context": {"task_id": "3", "trial": 0}},
        },
    )
    assert out["ok"] is True, out
    rec = bridge.calls[-1]
    assert rec.route_source == "arguments_context"
    assert rec.task_id == "3" and rec.trial == 0
    assert len(bridge.calls) == before + 1
    # route_source 进 trace 记录
    assert bridge.calls[-1].record()["route_source"] == "arguments_context"


def test_params_context_still_compatible(bridge):
    """A①：params._context 旧客户端兼容。"""
    out = handle_request(
        bridge,
        "tools/call",
        {
            "name": "get_user_details",
            "arguments": {"user_id": "noah_brown_6181"},
            "_context": {"task_id": "3", "trial": 0},
        },
    )
    assert out["ok"] is True, out
    assert bridge.calls[-1].route_source == "params_context"


def test_env_context_fallback(tmp_path):
    """B④：无 _context 时用 RETAIL_MCP_TASK env 兜底。"""
    from retail_lab.mcp_bridge import parse_env_task

    b = RetailBridge()
    b.env_context = parse_env_task("3:0")
    out = handle_request(
        b,
        "tools/call",
        {"name": "get_user_details", "arguments": {"user_id": "noah_brown_6181"}},
    )
    assert out["ok"] is True, out
    assert b.calls[-1].route_source == "env"
    assert b.calls[-1].task_id == "3" and b.calls[-1].trial == 0


def test_env_context_conflict_rejected():
    """B④：env 与调用方 _context 冲突 → 拒绝并记 mcp_denied_call。"""
    from retail_lab.mcp_bridge import parse_env_task

    b = RetailBridge()
    b.env_context = parse_env_task("3:0")
    before = len(b.denied)
    out = handle_request(
        b,
        "tools/call",
        {
            "name": "get_user_details",
            "arguments": {"user_id": "noah_brown_6181", "_context": {"task_id": "4", "trial": 0}},
        },
    )
    assert out["ok"] is False and "context conflict" in out["error"]
    assert len(b.denied) == before + 1
    rec = b.denied[-1]
    assert rec.reason.startswith("context_conflict")
    assert rec.route_source == "arguments_context"
    assert rec.record()["route_source"] == "arguments_context"
    # 冲突不产生执行记录
    assert b.calls == []


def test_no_context_and_no_env_rejected():
    """B④：两者都无 → 拒绝（原 54-2 行为保持）。"""
    b = RetailBridge()
    out = handle_request(
        b,
        "tools/call",
        {"name": "get_user_details", "arguments": {"user_id": "noah_brown_6181"}},
    )
    assert out["ok"] is False and "task routing" in out["error"]
    assert b.denied and "缺 _context.task_id 或 _context.trial" in b.denied[-1].reason
    # 残缺 _context（有 task 无 trial）也不用 env 静默补
    b2 = RetailBridge()
    b2.env_context = {"task_id": "3", "trial": 0}
    out2 = handle_request(
        b2,
        "tools/call",
        {
            "name": "get_user_details",
            "arguments": {"user_id": "noah_brown_6181", "_context": {"task_id": "3"}},
        },
    )
    assert out2["ok"] is False and "task routing" in out2["error"]


def test_list_tools_context_optional_property(bridge):
    """A②：16 个工具 inputSchema 都有 optional _context，不进 required。"""
    tools = bridge.list_tools()
    assert len(tools) == 16
    for t in tools:
        props = t["inputSchema"]["properties"]
        assert "_context" in props, t["name"]
        ctx = props["_context"]
        assert ctx["type"] == "object"
        assert set(ctx["properties"]) == {"task_id", "trial"}
        assert ctx["properties"]["task_id"]["type"] == "string"
        assert ctx["properties"]["trial"]["type"] == "integer"
        assert "_context" not in (t["inputSchema"].get("required") or [])


def test_parse_env_task_validation():
    """B③：RETAIL_MCP_TASK 解析与校验。"""
    from retail_lab.mcp_bridge import parse_env_task

    assert parse_env_task("3:0") == {"task_id": "3", "trial": 0}
    assert parse_env_task(" 12 : 2 ") == {"task_id": "12", "trial": 2}
    with pytest.raises(ValueError, match="trial 必须整数"):
        parse_env_task("3:x")
    with pytest.raises(ValueError, match="应为 task_id:trial"):
        parse_env_task("30")


# -- 阻塞 #2 修复：对外 MCP 响应按 CallToolResult 规范 ---------------------


def test_call_tool_result_content_is_text_block_array(bridge):
    """成功：content 为 [{type:"text",text}]，isError=false，structuredContent 带 ok/mutates_state。"""
    from retail_lab.mcp_bridge import to_call_tool_result

    inner = bridge.call_tool(
        "get_user_details",
        {"user_id": "noah_brown_6181"},
        task_id="3",
        trial=0,
        route_source="params_context",
    )
    r = to_call_tool_result(inner)
    assert isinstance(r["content"], list)
    assert all(b["type"] == "text" for b in r["content"])
    assert r["isError"] is False
    assert r["structuredContent"]["ok"] is True
    assert "mutates_state" in r["structuredContent"]


def test_call_tool_result_failure_is_error_text(bridge):
    """失败：错误文本进 text block，isError=true，MCP 层不抛协议错。"""
    from retail_lab.mcp_bridge import to_call_tool_result

    inner = bridge.call_tool(
        "get_order_details",
        {"order_id": "#W9999999", "user_id": "noah_brown_6181"},
        task_id="3",
        trial=0,
        route_source="params_context",
    )
    assert inner["ok"] is False  # 内部形状仍是旧 dict（单测口径不变）
    r = to_call_tool_result(inner)
    assert isinstance(r["content"], list) and r["content"][0]["type"] == "text"
    assert r["isError"] is True
    assert r["content"][0]["text"]  # 错误文本非空
    assert r["structuredContent"]["ok"] is False


def test_call_tool_result_denied_and_missing_routing_shapes():
    """拒绝路径（缺路由/冲突/白名单外）也必须包装为规范 CallToolResult。"""
    from retail_lab.mcp_bridge import to_call_tool_result

    b = RetailBridge()
    missing = handle_request(
        b, "tools/call", {"name": "get_user_details", "arguments": {"user_id": "x"}}
    )
    r = to_call_tool_result(missing)
    assert r["isError"] is True and r["content"][0]["type"] == "text"
    assert "task routing" in r["content"][0]["text"]
    # 白名单外
    denied = handle_request(
        b, "tools/call", {"name": "shell", "arguments": {}, "_context": {"task_id": "3", "trial": 0}}
    )
    r2 = to_call_tool_result(denied)
    assert r2["isError"] is True and r2["content"][0]["type"] == "text"


def test_stdio_tools_call_all_outbound_shapes_are_call_tool_result():
    """stdio 边界：成功、失败、拒绝三类 tools/call 出栈响应全部为规范形状。"""
    from retail_lab.mcp_bridge.__main__ import serve
    import io

    b_lines = [
        {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": p}
        for i, p in enumerate(
            [
                {  # 成功
                    "name": "get_user_details",
                    "arguments": {"user_id": "noah_brown_6181", "_context": {"task_id": "3", "trial": 0}},
                },
                {  # 失败（订单不存在）
                    "name": "get_order_details",
                    "arguments": {"order_id": "#W9999999", "user_id": "noah_brown_6181", "_context": {"task_id": "3", "trial": 0}},
                },
                {  # 拒绝（缺路由）
                    "name": "get_user_details",
                    "arguments": {"user_id": "noah_brown_6181"},
                },
            ]
        )
    ]
    out = io.StringIO()
    serve(io.StringIO("\n".join(json.dumps(x) for x in b_lines) + "\n"), out)
    responses = [json.loads(x)["result"] for x in out.getvalue().strip().splitlines()]
    assert len(responses) == 3
    for r in responses:
        assert isinstance(r["content"], list)
        assert all(b["type"] == "text" for b in r["content"])
        assert r["isError"] in (True, False)
    assert [r["isError"] for r in responses] == [False, True, True]


# -- M3-3 task0 失控事故根因修复（2026-11-28） ------------------------------


def test_context_description_no_must_carry_wording(bridge):
    """① schema 措辞：不说「必须携带」，写明 optional + env 兜底 + 不要编造。"""
    for t in bridge.list_tools():
        desc = t["inputSchema"]["properties"]["_context"]["description"]
        assert "每次调用必须携带" not in desc, t["name"]
        assert "可选" in desc
        assert "RETAIL_MCP_TASK" in desc
        assert "不要自行编造" in desc


def test_conflict_error_text_is_self_correcting():
    """② 冲突拒绝文本带 env 实际 (task_id, trial) 与两条改法。"""
    b = RetailBridge()
    b.env_context = {"task_id": "0", "trial": 0}
    out = handle_request(
        b,
        "tools/call",
        {
            "name": "get_user_details",
            "arguments": {"user_id": "x", "_context": {"task_id": "3", "trial": 1}},
        },
    )
    assert out["ok"] is False
    err = out["error"]
    assert "task_id='0'" in err
    assert "trial=0" in err
    assert "去掉 _context 参数重试" in err
    # 提示的正确值可直接复制使用
    assert "'task_id': '0'" in err and "'trial': 0" in err


def test_env_context_is_dataclass_field():
    """③ MINOR 54-6：env_context 是显式 dataclass 字段，默认 None。"""
    import dataclasses

    fields = {f.name: f for f in dataclasses.fields(RetailBridge)}
    assert "env_context" in fields
    assert RetailBridge().env_context is None


# -- 方案 A：per-(task,trial) 状态落盘（M3-5 infra 缺陷修复，Chief 派单） --

from retail_lab.mcp_bridge.server import (  # noqa: E402
    BridgeStateError,
    RetailBridge as _RB,
    _atomic_write_json,
    _load_persisted_state,
    _persist_state,
    _reset_persisted_state,
    _state_file_path,
    _state_lock,
)
from retail_lab.mcp_bridge.__main__ import make_bridge as _make_bridge  # noqa: E402


def _write_address(b: RetailBridge, task_id: str, trial: int, street: str) -> dict:
    uid = next(iter(b.env_for(task_id, trial).tools.db.model_dump()["users"].keys()))
    return b.call_tool(
        "modify_user_address",
        {
            "user_id": uid,
            "address1": street,
            "address2": "",
            "city": "X",
            "state": "CA",
            "country": "USA",
            "zip": "00000",
        },
        task_id=task_id,
        trial=trial,
    )


def test_state_persistence_across_processes(tmp_path):
    """① 两个独立 bridge 进程（同 state_dir）：A 写 → B 读回可见。"""
    b1 = RetailBridge(state_dir=tmp_path)
    out = _write_address(b1, "3", 0, "1 Persistent St")
    assert out["ok"] is True
    # 独立进程模拟：全新 RetailBridge，仅靠状态文件回灌
    b2 = RetailBridge(state_dir=tmp_path)
    env2 = b2.env_for("3", 0)
    dump2 = env2.tools.db.model_dump()
    uid = next(iter(dump2["users"].keys()))
    assert dump2["users"][uid]["address"]["address1"] == "1 Persistent St"
    # db_sha256 跨进程一致
    assert b1.db_sha256("3", 0) == b2.db_sha256("3", 0)
    # ② 同进程仍正常（旧行为不回归）
    out2 = _write_address(b1, "3", 0, "2 Same Proc St")
    assert out2["ok"] is True
    assert "2 Same Proc St" in b1.env_for("3", 0).tools.db.model_dump()["users"][uid]["address"]["address1"]
    # 只读调用不落盘（mtime/seq 不变）
    seq_before = b1._state_seqs[("3", 0)]
    b1.call_tool("get_user_details", {"user_id": uid}, task_id="3", trial=0)
    assert b1._state_seqs[("3", 0)] == seq_before


def test_state_atomic_write_no_partial_file(tmp_path):
    """③ 原子性：写盘中断不留半文件（tmp 残留不污染正式文件名）。"""
    payload = {"a": 1}
    path = tmp_path / "state.json"
    _atomic_write_json(path, payload)
    assert json.loads(path.read_text()) == payload
    # 模拟中断：写 tmp 到一半崩溃 → 正式文件不受影响
    bad_tmp = path.with_name(path.name + ".tmp.crash")
    with open(bad_tmp, "w") as f:
        f.write('{"partial": ')
    # 正式文件仍完整
    assert json.loads(path.read_text()) == payload
    bad_tmp.unlink()


def test_state_corrupt_file_fail_closed(tmp_path):
    """④ 损坏状态文件 → fail-closed 报错，不静默 fresh。"""
    _persist_state(tmp_path, "3", 0, {"users": {}}, 1)
    # 篡改状态文件（sha 将对不上）
    p = _state_file_path(tmp_path, "3", 0)
    data = json.loads(p.read_text())
    data["db"]["users"]["injected"] = {"evil": True}
    p.write_text(json.dumps(data, separators=(",", ":")))
    b = RetailBridge(state_dir=tmp_path)
    with pytest.raises(BridgeStateError, match="sha 校验失败"):
        b.env_for("3", 0)
    # 解析失败同样 fail-closed
    p.write_text("{not json")
    with pytest.raises(BridgeStateError, match="状态文件损坏"):
        b.env_for("3", 0)


def test_state_lock_serializes_same_key(tmp_path):
    """⑤ 锁并发：同 (task,trial) 串行化，持锁时第二把锁超时报错。"""
    fh1 = _state_lock(tmp_path, "3", 0, timeout_s=0.3)
    try:
        with pytest.raises(BridgeStateError, match="状态锁等待超时"):
            _state_lock(tmp_path, "3", 0, timeout_s=0.3)
    finally:
        fh1.close()
    # 释放后可再取
    fh2 = _state_lock(tmp_path, "3", 0, timeout_s=1.0)
    fh2.close()
    # 不同键不互斥
    fh3 = _state_lock(tmp_path, "3", 1, timeout_s=0.3)
    fh3.close()


def test_state_trial_isolation(tmp_path):
    """⑥ 不同 trial 隔离：trial0 的写不进 trial1；reset 清空状态。"""
    b = RetailBridge(state_dir=tmp_path)
    _write_address(b, "3", 0, "Trial Zero St")
    fresh = RetailBridge(state_dir=tmp_path)
    dump1 = fresh.env_for("3", 1).tools.db.model_dump()
    uid = next(iter(dump1["users"].keys()))
    assert dump1["users"][uid]["address"]["address1"] != "Trial Zero St"
    assert not _state_file_path(tmp_path, "3", 1).exists()
    # reset：清进程缓存+删文件
    b.reset_task_state("3", 0)
    assert not _state_file_path(tmp_path, "3", 0).exists()
    after = b.env_for("3", 0).tools.db.model_dump()
    assert after["users"][uid]["address"]["address1"] != "Trial Zero St"


def test_state_seq_and_audit_fields(tmp_path):
    """state_seq 单调递增且记录到 ExecutedCall；make_bridge 读 env 目录。"""
    import os

    b = RetailBridge(state_dir=tmp_path)
    _write_address(b, "3", 0, "A St")
    _write_address(b, "3", 0, "B St")
    writes = [c for c in b.calls if c.mutates and c.ok]
    assert [c.state_seq for c in writes] == [1, 2]
    assert all(c.state_sha256 for c in writes)
    assert writes[0].state_sha256 != writes[1].state_sha256
    ps = _load_persisted_state(tmp_path, "3", 0)
    assert ps.state_seq == 2
    # trace 记录含审计字段
    recs = [r for r in b.trace_records() if r["record_kind"] == "mcp_tool_call"]
    assert all("state_seq" in r for r in recs if r["mutates_state"] and r["ok"])
    # make_bridge 注入 state_dir（env 未设 → 默认目录；不写盘仅设属性）
    os.environ["RETAIL_MCP_STATE_DIR"] = str(tmp_path / "mk")
    try:
        mb = _make_bridge()
        assert mb.state_dir == Path(str(tmp_path / "mk"))
    finally:
        os.environ.pop("RETAIL_MCP_STATE_DIR", None)
