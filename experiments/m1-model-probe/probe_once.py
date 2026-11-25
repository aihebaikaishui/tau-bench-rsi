#!/usr/bin/env python3
"""单次非评分模型探针：不重试，记录请求/响应/usage。密钥只从环境读取，不落盘。"""
import json, os, sys, time, urllib.request, urllib.error, uuid
from pathlib import Path

BASE = "http://127.0.0.1:8787/v1/messages"
key = os.environ.get("DSH_SECRET_KARE_GATEWAY_KEY")
if not key:
    sys.exit("KEY_MISSING")

model, out_name = sys.argv[1], sys.argv[2]
flags = set(sys.argv[3:])
omit_temperature = "no-temperature" in flags
max_tokens = 32
for f in flags:
    if f.startswith("max-tokens="):
        max_tokens = int(f.split("=", 1)[1])
body = {
    "model": model,
    "max_tokens": max_tokens,
    "messages": [{"role": "user", "content": "Reply with exactly: PROBE_OK"}],
}
if not omit_temperature:
    body["temperature"] = 0
if "reasoning-none" in flags:
    body["reasoning_effort"] = "none"
raw = json.dumps(body).encode()
req = urllib.request.Request(BASE, data=raw, method="POST", headers={
    "Content-Type": "application/json",
    "Authorization": f"Bearer {key}",
    "anthropic-version": "2023-06-01",
})
out = {"probe_id": str(uuid.uuid4()), "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
       "endpoint": BASE, "request": body, "request_sha256_body": None}
t0 = time.time()
try:
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = r.read().decode()
        out.update(http_status=r.status, response_headers={"request-id": r.headers.get("request-id"),
                     "x-request-id": r.headers.get("x-request-id"),
                     "kare": {k.lower(): v for k, v in r.headers.items() if k.lower().startswith("x-kare")}}, response_text=txt)
        try: out["response"] = json.loads(txt)
        except Exception: pass
except urllib.error.HTTPError as e:
    out.update(http_status=e.code, response_text=e.read().decode(errors="replace"))
except Exception as e:
    out.update(error=type(e).__name__, error_message=str(e))
out["elapsed_seconds"] = round(time.time() - t0, 3)
resp = out.get("response") or {}
out["response_id"] = resp.get("id")
out["usage"] = resp.get("usage")
out["stop_reason"] = resp.get("stop_reason")
out["cost_usd"] = None  # Kimi 单价未确认，按纪律记 null，不补 0
Path(f"experiments/m1-model-probe/{out_name}").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({k: out.get(k) for k in ("http_status", "response_id", "usage", "stop_reason", "error", "error_message", "elapsed_seconds")}, ensure_ascii=False))
