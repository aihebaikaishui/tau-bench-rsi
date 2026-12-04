"""MCP stdio 入口：python -m retail_lab.mcp_bridge （DSH 用 stdio 连接）。

JSON-RPC over stdio（LSP 风格、Content-Length 头可选、行分隔 JSON 兼容）。
DSH 的 MCP client 连接后：
  initialize → notifications/initialized → tools/list → tools/call
每个 tools/call 的路由（task_id, trial）解析优先级：
  arguments._context > params._context > 进程 env RETAIL_MCP_TASK（B 通道，
  形如 "task_id:trial"，由 DSH buildChildEnv 注入；启动时解析校验，
  与调用方 _context 冲突即拒、不静默择一）。
"""

from __future__ import annotations

import json
import os
import sys

from .server import (
    BridgeProtocolError,
    RetailBridge,
    clock_marker,
    handle_request,
    to_call_tool_result,
)


def parse_env_task(raw: str) -> dict:
    """解析 RETAIL_MCP_TASK="task_id:trial"；trial 必须整数，否则抛错。"""
    raw = (raw or "").strip()
    task_id, sep, trial_raw = raw.partition(":")
    if not sep or not task_id:
        raise ValueError(f"RETAIL_MCP_TASK 非法: {raw!r}（应为 task_id:trial）")
    task_id = task_id.strip()
    try:
        trial = int(trial_raw)
    except ValueError as e:
        raise ValueError(
            f"RETAIL_MCP_TASK 非法: {raw!r}（trial 必须整数，得 {trial_raw!r}）"
        ) from e
    return {"task_id": task_id, "trial": trial}


def make_bridge() -> RetailBridge:
    bridge = RetailBridge()
    raw = os.environ.get("RETAIL_MCP_TASK")
    if raw is not None:
        bridge.env_context = parse_env_task(raw)
    # 方案 A（M3-5 缺陷修复）：DSH 每次调用新起 bridge 子进程，
    # per-(task,trial) DB 状态经 RETAIL_MCP_STATE_DIR 落盘共享。
    from .server import _state_env_dir

    bridge.state_dir = _state_env_dir()
    # M3.1 G4：expected-state 状态机开关（默认关 = 正式 150 格路径原行为）
    bridge.expected_state = os.environ.get(
        "RETAIL_MCP_EXPECTED_STATE", "").strip() not in ("", "0", "false")
    return bridge


def serve(stdin=None, stdout=None, bridge: RetailBridge | None = None) -> None:
    bridge = bridge or make_bridge()
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    # M3.1 P1 同钟测量（只读观测）：RETAIL_MCP_CLOCK_MARKERS 指向标记文件时，
    # 进程生命周期关键点追加一行 JSONL {marker, time_ns, pid}；未设置时零行为。
    clock_marker("bridge_start")
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700}}
            stdout.write(json.dumps(resp) + "\n")
            stdout.flush()
            continue
        method = req.get("method", "")
        req_id = req.get("id")
        try:
            result = handle_request(bridge, method, req.get("params") or {})
            if method in ("initialize", "tools/list"):
                clock_marker(f"{method}_ok")
            # 对外 MCP 响应按规范：tools/call 必须是 CallToolResult
            # （content: ContentBlock[] + isError），内部形状在 stdio 边界
            # 包装（阻塞 #2 修复）。其余方法（tools/list 等）原样。
            if method == "tools/call":
                result = to_call_tool_result(result)
            if method.startswith("notifications/"):
                continue  # notification 不回包
            resp = {"jsonrpc": "2.0", "id": req_id, "result": result}
        except BridgeProtocolError as e:
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": str(e)},
            }
        except Exception as e:  # server 内部错误：结构化回包，不崩进程
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": f"internal: {e}"},
            }
        stdout.write(json.dumps(resp) + "\n")
        stdout.flush()


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 3 and sys.argv[1] == "--serve-http":
        # M3.1 G4 常驻 sidecar：python -m retail_lab.mcp_bridge --serve-http <port>
        from .http_server import serve_http

        serve_http(int(sys.argv[2]), make_bridge())
    else:
        serve()
