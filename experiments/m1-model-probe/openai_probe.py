#!/usr/bin/env python3
"""A1 OpenAI 路由单次付费探针：不重试；thinking 只记长度+sha，不落正文。"""
import hashlib, json, os, sys, time, urllib.request, urllib.error, uuid
from pathlib import Path

BASE = "http://127.0.0.1:8787/v1/chat/completions"
key = os.environ.get("DSH_SECRET_KARE_GATEWAY_KEY")
if not key:
    sys.exit("KEY_MISSING")
model, out_name = sys.argv[1], sys.argv[2]
body = {"model": model, "max_tokens": 512,
        "messages": [{"role": "user", "content": "Reply with exactly: PROBE_OK"}],
        "reasoning_effort": "none"}
req = urllib.request.Request(BASE, data=json.dumps(body).encode(), method="POST", headers={
    "Content-Type": "application/json", "Authorization": f"Bearer {key}"})
out = {"probe_id": str(uuid.uuid4()), "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
       "endpoint": BASE, "request": body}
t0 = time.time()
try:
    with urllib.request.urlopen(req, timeout=180) as r:
        txt = r.read().decode()
        out.update(http_status=r.status, response_text=txt,
                   response_headers={k.lower(): v for k, v in r.headers.items() if k.lower().startswith("x-kare")})
        out["response"] = json.loads(txt)
except urllib.error.HTTPError as e:
    out.update(http_status=e.code, response_text=e.read().decode(errors="replace"),
               response_headers={k.lower(): v for k, v in e.headers.items() if k.lower().startswith("x-kare")})
except Exception as e:
    out.update(error=type(e).__name__, error_message=str(e))
out["elapsed_seconds"] = round(time.time() - t0, 3)
resp = out.get("response") or {}
choice = (resp.get("choices") or [{}])[0]
msg = choice.get("message") or {}
reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
out["response_model"] = resp.get("model")
out["finish_reason"] = choice.get("finish_reason")
out["text"] = msg.get("content")
out["reasoning_chars"] = len(reasoning)
out["reasoning_sha256"] = hashlib.sha256(reasoning.encode()).hexdigest() if reasoning else None
out["thinking_persisted_in_probe"] = bool(reasoning)
out["usage"] = resp.get("usage")
out["cost_usd"] = None  # Kimi 单价未确认，不补 0
# 落盘前剥离 thinking 正文：只保留长度与 sha
if isinstance(msg, dict) and "reasoning_content" in msg:
    msg["reasoning_content"] = f"<stripped:{out['reasoning_chars']} chars sha256={out['reasoning_sha256']}>"
    out["response_text"] = json.dumps(out["response"], ensure_ascii=False)  # 不落 thinking 正文
Path(f"experiments/m1-model-probe/{out_name}").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({k: out.get(k) for k in ("http_status", "response_model", "finish_reason", "text",
      "reasoning_chars", "usage", "cost_usd", "error", "error_message")}, ensure_ascii=False))
