"""M1-6 验收④：A1 路由的结构化输出（json_schema）探针。

只用于验收证据，不参与正式实验。把「请求构造」和「响应解析」放在这里，
CLI 在 `scripts/probe_structured_output.py`，这样单测可以用本地假网关
（$0、不联网）验证 `response_format` 真的进了请求体、返回的 JSON 能解析。
真实探针必须由 Evaluator 在用户批准的预算内执行，本模块不发请求也读不到 key。
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

SCHEMA_NAME = "retail_structured_probe"
SCHEMA_VERSION = "m1-6-structured/1"

# 故意用一个「答案可判定、字段类型可校验」的小 schema：模型只要按 schema
# 输出就能通过；失败时能区分「JSON 不合法」与「字段缺失/类型错」。
STRUCTURED_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["ok"]},
        "task_id": {"type": "string"},
        "confidence": {"type": "integer", "minimum": 0, "maximum": 100},
    },
    "required": ["status", "task_id", "confidence"],
    "additionalProperties": False,
}

PROMPT = (
    "Return only a JSON object matching the schema. "
    "Set status to \"ok\", task_id to \"6\", and confidence to 90."
)


def structured_request_kwargs(
    model: str,
    api_base: str,
    *,
    max_tokens: int = 256,
    reasoning_effort: str = "none",
) -> dict:
    """构造一次 OpenAI Chat Completions + json_schema 请求（不联网）。"""
    return {
        "model": model,
        "api_base": api_base,
        "messages": [{"role": "user", "content": PROMPT}],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": SCHEMA_NAME,
                "strict": True,
                "schema": STRUCTURED_SCHEMA,
            },
        },
        "max_tokens": max_tokens,
        "reasoning_effort": reasoning_effort,
        # LiteLLM 的 openai 客户端默认不带这个参数，必须显式 allow（与 run_trace 同口径）。
        "allowed_openai_params": ["reasoning_effort"],
    }


def request_wire_sha256(kwargs: dict) -> str:
    """请求体（本仓库构造的这一层）的 canonical sha256；不含 key。"""
    canonical = json.dumps(kwargs, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def parse_structured_reply(reply: Any) -> dict:
    """解析并校验模型输出；返回 `{valid, payload, errors, raw_content}`。"""
    choices = getattr(reply, "choices", None) or []
    raw = None
    if choices:
        raw = getattr(getattr(choices[0], "message", None), "content", None)
    errors: list[str] = []
    payload = None
    if not isinstance(raw, str) or not raw.strip():
        errors.append("empty_content")
    else:
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"invalid_json:{exc.msg}")
    if isinstance(payload, dict):
        if payload.get("status") != "ok":
            errors.append("status_not_ok")
        if not isinstance(payload.get("task_id"), str):
            errors.append("task_id_not_string")
        confidence = payload.get("confidence")
        if not isinstance(confidence, int) or not 0 <= confidence <= 100:
            errors.append("confidence_not_int_0_100")
        extra = set(payload) - set(STRUCTURED_SCHEMA["required"])
        if extra:
            errors.append(f"unexpected_keys:{sorted(extra)}")
    elif payload is not None:
        errors.append("payload_not_object")
    return {"valid": not errors, "payload": payload, "errors": errors, "raw_content": raw}


def gateway_headers(reply: Any) -> dict | None:
    headers = getattr(reply, "_response_headers", None) or {}
    keys = (
        "x-kare-model",
        "x-kare-reasoning-effort",
        "x-kare-wire-sha256",
        "x-kare-stripped-params",
    )
    picked: dict[str, str] = {}
    for key in keys:
        value = headers.get(key)
        if value is None:  # Anthropic 路由给头加 llm_provider- 前缀
            value = headers.get(f"llm_provider-{key}")
        if value is not None:
            picked[key] = str(value)
    return picked or None


def usage_of(reply: Any) -> dict:
    usage = getattr(reply, "usage", None)
    if usage is None:
        return {"input_tokens": None, "output_tokens": None}
    return {
        "input_tokens": getattr(usage, "prompt_tokens", None),
        "output_tokens": getattr(usage, "completion_tokens", None),
    }


def run_structured_probe(
    model: str,
    *,
    api_base: str,
    max_tokens: int = 256,
    reasoning_effort: str = "none",
) -> dict:
    """发一次真实探针并返回可落盘的证据（调用方负责预算与密钥环境）。"""
    import litellm

    kwargs = structured_request_kwargs(
        model,
        api_base,
        max_tokens=max_tokens,
        reasoning_effort=reasoning_effort,
    )
    reply = litellm.completion(**kwargs)
    parsed = parse_structured_reply(reply)
    return {
        "schema_version": SCHEMA_VERSION,
        "schema_name": SCHEMA_NAME,
        "schema": STRUCTURED_SCHEMA,
        "model": model,
        "api_base": api_base,
        "request": kwargs,
        "request_sha256": request_wire_sha256(kwargs),
        "response_headers": gateway_headers(reply),
        "usage": usage_of(reply),
        "parsed": parsed,
        "upstream_cost_usd": getattr(reply, "cost", None),
    }
