"""M1-6 验收④：结构化输出探针的 $0 单测（本地假网关，不联网）。"""

from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab import gateway_probe as probe  # noqa: E402


def test_request_carries_json_schema_and_effort():
    kwargs = probe.structured_request_kwargs("openai/global.moonshotai.kimi-k3", "http://gw/v1")
    assert kwargs["response_format"]["type"] == "json_schema"
    assert kwargs["response_format"]["json_schema"]["strict"] is True
    assert kwargs["response_format"]["json_schema"]["schema"] == probe.STRUCTURED_SCHEMA
    assert kwargs["reasoning_effort"] == "none"
    assert kwargs["allowed_openai_params"] == ["reasoning_effort"]
    assert kwargs["max_tokens"] == 256


def test_parse_structured_reply_valid_and_invalid():
    ok = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content='{"status": "ok", "task_id": "6", "confidence": 90}'
                )
            )
        ]
    )
    parsed = probe.parse_structured_reply(ok)
    assert parsed["valid"] is True
    assert parsed["payload"] == {"status": "ok", "task_id": "6", "confidence": 90}

    bad = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="not json"))]
    )
    assert probe.parse_structured_reply(bad)["valid"] is False

    missing = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content='{"status": "ok"}'))]
    )
    result = probe.parse_structured_reply(missing)
    assert result["valid"] is False
    assert "task_id_not_string" in result["errors"]


@pytest.fixture()
def fake_gateway(monkeypatch):
    captured: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("content-length", 0))
            captured["body"] = json.loads(self.rfile.read(length))
            captured["auth"] = self.headers.get("authorization")
            body = json.dumps(
                {
                    "id": "chatcmpl-probe",
                    "object": "chat.completion",
                    "created": 1,
                    "model": "global.moonshotai.kimi-k3",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": '{"status":"ok","task_id":"6","confidence":90}',
                            },
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 120, "completion_tokens": 20, "total_tokens": 140},
                }
            ).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("x-kare-model", "global.moonshotai.kimi-k3")
            self.send_header("x-kare-wire-sha256", "w1")
            self.send_header("x-kare-reasoning-effort", "none")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # 静音
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("OPENAI_API_KEY", "test-gateway-key")
    try:
        yield server, captured
    finally:
        server.shutdown()
        server.server_close()


def test_real_probe_path_against_fake_gateway(fake_gateway):
    server, captured = fake_gateway
    base = f"http://127.0.0.1:{server.server_address[1]}/v1"
    result = probe.run_structured_probe("openai/global.moonshotai.kimi-k3", api_base=base)

    assert captured["body"]["response_format"]["type"] == "json_schema"
    assert captured["body"]["reasoning_effort"] == "none"
    assert captured["body"]["model"] == "global.moonshotai.kimi-k3"
    assert captured["auth"] == "Bearer test-gateway-key"
    assert result["parsed"]["valid"] is True
    assert result["usage"] == {"input_tokens": 120, "output_tokens": 20}
    assert result["response_headers"]["x-kare-wire-sha256"] == "w1"
    assert len(result["request_sha256"]) == 64
    # MINOR：请求体与 schema 也要随 artifact 落盘
    assert result["schema"] == probe.STRUCTURED_SCHEMA
    assert result["schema_name"] == probe.SCHEMA_NAME
    assert result["request"]["response_format"]["json_schema"]["schema"] == probe.STRUCTURED_SCHEMA
    assert probe.request_wire_sha256(result["request"]) == result["request_sha256"]
