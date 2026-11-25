#!/usr/bin/env python3
"""M1-6 零成本 wire 预检：只调 count_tokens，不生成 token。"""
import json, os, sys, urllib.request, urllib.error
from pathlib import Path

BASE = "http://127.0.0.1:8787"
key = os.environ.get("DSH_SECRET_KARE_GATEWAY_KEY")
if not key:
    sys.exit("KEY_MISSING")

def post(path, payload):
    req = urllib.request.Request(BASE + path, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                 "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, dict(r.headers), r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode(errors="replace")

msgs = [{"role": "user", "content": "Reply with exactly: PROBE_OK"}]
tau2_tools = [{"name": "get_order_details", "description": "Get order details by order id.",
    "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}}]
dsh_style_tools = [{"name": "read_file", "description": "Read a UTF-8 text file.",
    "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}]

cases = []
def add(name, payload):
    status, headers, body = post("/v1/messages/count_tokens", payload)
    cases.append({"name": name, "request": payload, "http_status": status,
                  "response": body, "headers": {k.lower(): v for k, v in headers.items() if k.lower().startswith("x-kare")}})

base = {"model": "global.moonshotai.kimi-k3", "messages": msgs}
for effort in ["none", "none", "low", "medium", "high"]:
    add(f"effort={effort}", {**base, "reasoning_effort": effort})
add("tau2-tools effort=none", {**base, "reasoning_effort": "none", "tools": tau2_tools})
add("dsh-style-tools effort=none", {**base, "reasoning_effort": "none", "tools": dsh_style_tools})
add("k3.1 effort=none", {"model": "global.moonshotai.kimi-k3.1", "messages": msgs, "reasoning_effort": "none"})

out = {"endpoint": BASE, "note": "count_tokens only; no generation", "cases": cases}
Path("experiments/m1-model-probe/wire-preflight.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
for c in cases:
    print(json.dumps({"case": c["name"], "http": c["http_status"],
                      "tokens": (json.loads(c["response"]).get("input_tokens") if c["http_status"] == 200 else None),
                      "wire_sha": c["headers"].get("x-kare-wire-sha256"),
                      "effort_hdr": c["headers"].get("x-kare-reasoning-effort")}, ensure_ascii=False))
