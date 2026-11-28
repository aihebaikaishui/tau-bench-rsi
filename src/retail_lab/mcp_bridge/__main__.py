"""MCP stdio 入口：python -m retail_lab.mcp_bridge （DSH 用 stdio 连接）。

JSON-RPC over stdio（LSP 风格、Content-Length 头可选、行分隔 JSON 兼容）。
DSH 的 MCP client 连接后：
  initialize → notifications/initialized → tools/list → tools/call
每个 tools/call 携带 `_context: {task_id, trial}` 做 per-task DB 路由。
"""

from __future__ import annotations

import json
import sys

from .server import BridgeProtocolError, RetailBridge, handle_request


def serve(stdin=None, stdout=None) -> None:
    bridge = RetailBridge()
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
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
    serve()
