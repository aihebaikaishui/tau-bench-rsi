"""M3.1 G4 常驻 bridge：MCP streamable-http 传输层（sidecar 复用）。

设计（docs/M3.1_REWORK_REPORT.md §4 方案 A，只动传输层与生命周期）：
- 一个 bridge 进程跨 step/跨 invocation 复用（`--serve-http <port>`），
  DSH 侧 mcp-client 用 `transport: streamable-http` 连接；
- 路由按请求 URL：POST /mcp/<task_id>/<trial>（driver 每步经
  process.env.M31_MCP_URL 模板注入当前 (task,trial)）；
- 响应为单 JSON（streamable-http 允许 application/json 非 SSE 回包）；
  GET 返回 405（规范允许）；notification 回 202；
- R24 语义不变：每次 env_for / _persist_after_write 仍走落盘 + fail-closed
  sha + flock，进程内 envs 缓存不作为跨进程事实源；
- 时钟打点沿用 RETAIL_MCP_CLOCK_MARKERS（与 P1 同一机制）：
  每请求记 http_request / initialize_ok / tools_list_ok。

本模块只增不改：stdio 路径（__main__.serve）零改动。
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .server import BridgeProtocolError, RetailBridge, clock_marker, handle_request


def make_handler(bridge: RetailBridge):
    class McpHttpHandler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # 静默
            pass

        def _route(self) -> None:
            """POST /mcp/<task_id>/<trial> → 设置 per-request 路由上下文。"""
            parts = [p for p in self.path.split("/") if p]
            # parts == ["mcp", task_id, trial]
            if len(parts) == 3 and parts[0] == "mcp":
                bridge.env_context = {"task_id": parts[1], "trial": int(parts[2])}
            elif len(parts) == 1 and parts[0] == "mcp":
                return  # 无路由段：沿用 bridge 现有 env_context（如有）
            else:
                raise BridgeProtocolError(f"未知 MCP 路径: {self.path}")

        def do_GET(self):  # noqa: N802
            self.send_response(405)
            self.send_header("Allow", "POST")
            self.end_headers()

        def do_POST(self):  # noqa: N802
            n = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(n) if n else b""
            # G4 driver 管理面：per-(task,trial) reset（清 sidecar 进程内
            # envs 缓存 + 删落盘 state + 重建 fresh marker，规则 6）。
            if self.path == "/admin/reset":
                try:
                    q = json.loads(body.decode("utf-8"))
                    bridge.reset_task_state(str(q["task_id"]), int(q["trial"]),
                                            run_id=str(q.get("run_id", "")))
                    data = json.dumps({"ok": True}).encode()
                    self.send_response(200)
                except Exception as e:  # noqa: BLE001
                    data = json.dumps({"ok": False, "error": str(e)}).encode()
                    self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            try:
                req = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                payload, status = (
                    {"jsonrpc": "2.0", "id": None, "error": {"code": -32700}},
                    200,
                )
                self._respond(payload, status)
                return
            method = req.get("method", "")
            clock_marker("http_request")
            try:
                self._route()
                result = handle_request(bridge, method, req.get("params") or {})
                if method in ("initialize", "tools/list"):
                    clock_marker(f"{method}_ok")
                if method.startswith("notifications/"):
                    self.send_response(202)
                    self.end_headers()
                    return
                self._respond({"jsonrpc": "2.0", "id": req.get("id"),
                               "result": result}, 200)
            except BridgeProtocolError as e:
                self._respond({"jsonrpc": "2.0", "id": req.get("id"),
                               "error": {"code": -32601, "message": str(e)}}, 200)
            except Exception as e:  # noqa: BLE001
                self._respond({"jsonrpc": "2.0", "id": req.get("id"),
                               "error": {"code": -32603,
                                         "message": f"internal: {e}"}}, 200)

        def _respond(self, payload: dict, status: int) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return McpHttpHandler


def serve_http(port: int, bridge: RetailBridge) -> None:
    """启动常驻 HTTP server（阻塞；进程生命周期 = sidecar 生命周期）。"""
    clock_marker("bridge_start")
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(bridge))
    print(f"[mcp-bridge-http] listening 127.0.0.1:{port}", flush=True)
    httpd.serve_forever()
