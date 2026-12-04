"""判分模型（NL-assertion judge）运行时覆盖（M0-3b ⑧，ADR-0008）。

为什么是运行时覆盖而不是文件 patch
----------------------------------
上游 `src/tau2/config.py:49-50` 把 judge 钉成 `gpt-5.4-mini-2026-03-17` +
`reasoning_effort=low`，而 `ensure_locked()` 要求上游工作树干净（ADR-0006），
所以「把 patch 打进上游文件」和「门禁严格」互斥。上游的调用点恰好允许不改文件：

- `src/tau2/evaluator/evaluator_nl_assertions.py:3` 是**按值导入**
  （`from tau2.config import DEFAULT_LLM_NL_ASSERTIONS, ..._ARGS`），
- 但 `evaluator_nl_assertions.py:118`/`:121` 是**调用时查模块全局**。

因此覆盖 `tau2.evaluator.evaluator_nl_assertions` 模块上的这两个名字即可生效；
`tau2.config` 上的同名常量一起改，避免后续代码走另一条路径时读到旧值。
`configs/patches/0001-judge-glm5.patch` 仅作历史记录与回退方案，**不再 apply**。

纪律
----
`frozen.json` 必须记生效值与 `is_upstream_default=false`（TASKS M0-4 ⑤）：
用 `judge_record()` 取，`code_commit`/`applied_at`/`upstream_original` 都在里面。
密钥只从环境读，本模块不接触、不打印、不落盘（AGENTS.md §8）。
"""

from __future__ import annotations

import copy
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# 默认值：PC-008 选定的 Bedrock GLM-5 网关（本地），统一给 Agent/User/Judge。
# 实测（2026-11-24）：8787 网关暴露的是 **Anthropic Messages 协议**
# （`POST /v1/messages`；`/v1/chat/completions` 返回 404），所以模型前缀用
# `anthropic/`，`api_base` 由本模块塞进 args。网关自己的门禁 key 是
# `KARE_GATEWAY_KEY`（kare-harness `services/kare_ai/llm_gateway.py:395` 校验
# `x-api-key` 或 `Bearer`），**不是** 服务端用的 Bedrock token。
JUDGE_MODEL_DEFAULT = "anthropic/zai.glm-5"
JUDGE_BASE_URL_DEFAULT = "http://127.0.0.1:8787"
# 判分参数**沿用上游默认** `{"reasoning_effort": "low"}`（V2 §4.3.1 / TASKS M0-4 ⑤）：
# 换 judge 模型可以，改判分参数不行——那会让结果与原论文口径不可比。
# 8787 网关只把已知字段转成 Bedrock Converse，未知的 reasoning_effort 会被忽略，
# 因此实际入参整份记进 `judge_record()["args"]`，不做隐式改写。
JUDGE_ARGS_DEFAULT: dict = {"reasoning_effort": "low"}

MODEL_ENV = "RETAIL_LAB_JUDGE_MODEL"
BASE_URL_ENV = "RETAIL_LAB_JUDGE_BASE_URL"
REVISION_ENV = "RETAIL_LAB_JUDGE_REVISION"
# 客户端 key：先看专用变量，再看 kare-harness 网关约定变量，最后看文件变量。
API_KEY_ENV = "RETAIL_LAB_JUDGE_API_KEY"
GATEWAY_KEY_ENV = "KARE_GATEWAY_KEY"
API_KEY_FILE_ENV = "RETAIL_LAB_JUDGE_API_KEY_FILE"
# 不同 provider 前缀对应 LiteLLM 读取的进程变量名（key 本身只进进程环境）
_PROVIDER_KEY_ENV = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}

# 生效位置（写进 frozen.json，便于复核者直接定位）
APPLIED_AT = (
    "tau2.config.DEFAULT_LLM_NL_ASSERTIONS",
    "tau2.config.DEFAULT_LLM_NL_ASSERTIONS_ARGS",
    "tau2.evaluator.evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS",
    "tau2.evaluator.evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS_ARGS",
    "tau2.evaluator.evaluator_nl_assertions.generate",
)

# 实测：GLM-5 会把 JSON 包在 ```json 围栏里，而上游
# `evaluator_nl_assertions.py:123` 直接 `json.loads(assistant_message.content)`，
# 不剥围栏就必崩。拦截 `generate` 同时解决两件事（Chief m01010 的要求）：
# 剥离围栏、记下每次 judge 调用的实际模型与 usage（供 frozen.json 记账）。
_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


class JudgeOverrideError(RuntimeError):
    """judge 覆盖未生效却试图跑实验。"""


_state: dict | None = None
_calls: list[dict] = []
_original_generate = None

# Reviewer m01250：judge 的 generate 返回 AssistantMessage，LiteLLM 的响应头
# 在构造消息时已丢；由 run_trace 的 completion 捕获器注入「最近一次调用的头」。
_gateway_lookup: Any = None


def _judge_modules():
    import tau2.config as config
    import tau2.evaluator.evaluator_nl_assertions as evaluator

    return config, evaluator


def _git_head() -> str:
    try:
        # M76-1：剥宿主残缺 GIT_CONFIG_*（环境清理，不改 git 语义）
        env = {k: v for k, v in os.environ.items()
               if not k.startswith("GIT_CONFIG_")}
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
            env=env,
        ).stdout.strip()
    except Exception:  # noqa: BLE001 - 记账字段，取不到就如实写 unknown
        return "unknown"


def _resolve_api_key(model: str) -> tuple[bool, str]:
    """找出客户端 key 并导出到 LiteLLM 读取的变量名；返回 (是否存在, 来源描述)。

    纪律：key 只在进程环境里，不写进任何文件/日志/返回记录（AGENTS.md §8）。
    """
    provider = model.split("/", 1)[0] if "/" in model else ""
    target_env = _PROVIDER_KEY_ENV.get(provider)
    if target_env and os.environ.get(target_env):
        return True, f"env:{target_env}"

    for env_name in (API_KEY_ENV, GATEWAY_KEY_ENV):
        value = (os.environ.get(env_name) or "").strip()
        if value:
            if target_env:
                os.environ[target_env] = value
            return True, f"env:{env_name}"

    key_file = (os.environ.get(API_KEY_FILE_ENV) or "").strip()
    if key_file:
        try:
            value = Path(key_file).read_text(encoding="utf-8").strip()
        except OSError:
            return False, f"file:{key_file}(unreadable)"
        if value:
            if target_env:
                os.environ[target_env] = value
            return True, f"file:{key_file}"
        return False, f"file:{key_file}(empty)"

    return False, "none"


def strip_json_fence(text: str | None) -> str | None:
    """剥掉模型自己加的 ``` 围栏；没有围栏时只 strip 首尾空白。"""
    if not text:
        return text
    match = _FENCE_RE.search(text)
    if match:
        return match.group(1).strip()
    return text.strip()


def is_valid_json(text: str | None) -> bool:
    """judge 输出能否被上游 `json.loads` 解析（先剥围栏）。"""
    import json

    stripped = strip_json_fence(text)
    if not stripped:
        return False
    try:
        json.loads(stripped)
    except (json.JSONDecodeError, ValueError):
        return False
    return True


def _content_sha256(text: str | None) -> str | None:
    import hashlib

    if text is None:
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _prompt_digest(messages, *, system_only: bool = False) -> str | None:
    """按 §5.3 的 canonical 口径对 prompt 做 sha256（system_only 只取 system 段）。"""
    import hashlib
    import json

    if not messages:
        return None
    parts = []
    for message in messages:
        role = getattr(message, "role", None)
        content = getattr(message, "content", None)
        if system_only and role != "system":
            continue
        parts.append({"role": role, "content": content})
    if not parts:
        return None
    canonical = json.dumps(parts, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


GATEWAY_HEADER_KEYS = (
    "x-kare-model",
    "x-kare-reasoning-effort",
    "x-kare-wire-sha256",
    "x-kare-stripped-params",
)


def _gateway_headers(reply) -> dict | None:
    """从 LiteLLM 响应对象取网关回显头（M1-6 复审 MAJOR-2）；无头返回 None。"""
    headers = getattr(reply, "_response_headers", None) or {}
    picked: dict[str, str] = {}
    for key in GATEWAY_HEADER_KEYS:
        value = headers.get(key)
        if value is None:  # Anthropic 路由给头加 llm_provider- 前缀
            value = headers.get(f"llm_provider-{key}")
        if value is not None:
            picked[key] = str(value)
    return picked or None


def set_gateway_lookup(lookup: Any) -> None:
    """注入网关头查询函数（返回最近一次模型调用的 4 个头或 None）。"""
    global _gateway_lookup
    _gateway_lookup = lookup


def _record_call(kwargs: dict, reply) -> None:
    """记下一次 judge 调用的实际路由与用量（不含密钥）。"""
    raw = getattr(reply, "raw_data", None) or {}
    usage = getattr(reply, "usage", None) or {}
    details = (raw.get("usage") or {}).get("prompt_tokens_details") or {}
    cached_tokens = details.get("cached_tokens") if isinstance(details, dict) else None
    cache_write_tokens = (
        details.get("cache_write_tokens") if isinstance(details, dict) else None
    )
    messages = kwargs.get("messages") or []
    gateway = _gateway_headers(reply)
    if gateway is None and _gateway_lookup is not None:
        gateway = _gateway_lookup()
    _calls.append(
        {
            "call_name": kwargs.get("call_name"),
            "prompt_sha256": _prompt_digest(messages),
            "system_prompt_sha256": _prompt_digest(messages, system_only=True),
            "requested_model": kwargs.get("model"),
            "api_base": kwargs.get("api_base"),
            "response_model": raw.get("model"),
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "cached_tokens": cached_tokens,
            "cache_write_tokens": cache_write_tokens,
            "temperature": kwargs.get("temperature"),
            "reasoning_effort": kwargs.get("reasoning_effort"),
            "max_tokens": kwargs.get("max_tokens"),
            "api_model": kwargs.get("model"),
            "upstream_cost_usd": getattr(reply, "cost", None),
            "generation_time_seconds": getattr(reply, "generation_time_seconds", None),
            "response_sha256": _content_sha256(getattr(reply, "content", None)),
            "fence_stripped": False,
            "attempt": 1,
            "judge_retry": False,
            "json_valid": None,
            "gateway": gateway,
        }
    )


_budget_ledger = None
_budget_estimate_usd = 0.0


def set_budget_ledger(ledger, estimate_usd: float) -> None:
    """M80-A1：judge 调用同过预算闸（与主循环/fork 共用同一台账）。

    未设置时零行为（零付费测试路径不受影响）；设置了则每次 judge generate
    **调用前**检查，拒发即抛，judge 零调用。
    """
    global _budget_ledger, _budget_estimate_usd
    _budget_ledger = ledger
    _budget_estimate_usd = float(estimate_usd)


def install_generate_hook() -> None:
    """把 `evaluator_nl_assertions.generate` 换成记账 + 剥围栏的包装（幂等）。"""
    global _original_generate
    import tau2.evaluator.evaluator_nl_assertions as evaluator

    if getattr(evaluator.generate, "_retail_lab_hook", False):
        return

    _original_generate = evaluator.generate

    def hooked_generate(**kwargs):
        if _budget_ledger is not None:
            # M80-A1：judge 调用前过闸（拒发即抛，零 judge 调用）
            _budget_ledger.check_budget(_budget_estimate_usd)
        reply = _original_generate(**kwargs)
        _record_call(kwargs, reply)
        stripped = strip_json_fence(reply.content)
        valid = is_valid_json(stripped)
        _calls[-1]["json_valid"] = valid
        if not valid:
            # Chief m01940：只对非法 JSON 重试一次同一请求，不改判定语义。
            _calls[-1]["judge_retry"] = True
            _calls[-1]["retry_reason"] = "invalid_json"
            reply = _original_generate(**kwargs)
            _record_call(kwargs, reply)
            _calls[-1]["attempt"] = 2
            stripped = strip_json_fence(reply.content)
            _calls[-1]["json_valid"] = is_valid_json(stripped)
        if stripped != (reply.content or "").strip():
            reply.content = stripped
            _calls[-1]["fence_stripped"] = True
        return reply

    hooked_generate._retail_lab_hook = True  # type: ignore[attr-defined]
    evaluator.generate = hooked_generate


def reset_calls() -> None:
    """清空已记录的调用（每次 simulation 前调用，便于按 task 切片）。"""
    _calls.clear()


def provider_of(model: str | None) -> str:
    """`anthropic/zai.glm-5` → `anthropic`（无前缀时 `unknown`）。"""
    if not model or "/" not in model:
        return "unknown"
    return model.split("/", 1)[0]


def revision() -> str:
    """当前生效的 judge 版本标识（未覆盖时为 `unknown`）。"""
    return _state["revision"] if _state else "unknown"


def retry_policy() -> dict:
    """非法 JSON 重试策略的版本证据（Reviewer ceb6941 ⑤）。

    patch_sha256 是本文件（含 hook 实现）的 sha256，frozen 里与
    `is_upstream_default=false` 一起写，证明这是本地鲁棒性 patch。
    """
    import hashlib
    from pathlib import Path as _Path

    source = _Path(__file__).resolve().read_bytes()
    return {
        "max_retries": 1,
        "retry_on": "json_parse_error_only",
        "patch_sha256": hashlib.sha256(source).hexdigest(),
        "is_upstream_default": False,
    }


def judge_calls() -> list[dict]:
    """已发生的 judge 调用记录（供 frozen.json 对账与取证）。"""
    return copy.deepcopy(_calls)


def apply_judge_override(
    model: str | None = None,
    args: dict | None = None,
    base_url: str | None = None,
    revision: str | None = None,
) -> dict:
    """把 judge 常量换成 GLM-5 网关值，返回需写进 `frozen.json` 的记录。

    参数优先级：显式入参 > 环境变量 > 默认值。重复调用是幂等的，且**始终
    保留第一次看到的 `upstream_original`**（否则第二次调用会把 GLM-5 当成上游默认）。
    """
    global _state
    config, evaluator = _judge_modules()

    model = model or os.environ.get(MODEL_ENV) or JUDGE_MODEL_DEFAULT
    base_url = base_url or os.environ.get(BASE_URL_ENV) or JUDGE_BASE_URL_DEFAULT
    revision = revision or os.environ.get(REVISION_ENV) or "unknown"
    if args is None:
        effective_args = dict(JUDGE_ARGS_DEFAULT)
    else:
        effective_args = copy.deepcopy(args)
    effective_args.setdefault("api_base", base_url)

    if _state is None:
        upstream_original = {
            "model": config.DEFAULT_LLM_NL_ASSERTIONS,
            "args": copy.deepcopy(config.DEFAULT_LLM_NL_ASSERTIONS_ARGS),
        }
    else:
        upstream_original = _state["upstream_original"]  # 幂等：保留首份快照

    setattr(config, "DEFAULT_LLM_NL_ASSERTIONS", model)
    setattr(config, "DEFAULT_LLM_NL_ASSERTIONS_ARGS", dict(effective_args))
    setattr(evaluator, "DEFAULT_LLM_NL_ASSERTIONS", model)
    setattr(evaluator, "DEFAULT_LLM_NL_ASSERTIONS_ARGS", dict(effective_args))

    provider = model.split("/", 1)[0] if "/" in model else "unknown"
    key_present, key_source = _resolve_api_key(model)
    install_generate_hook()
    record = {
        "purpose": "nl_assertions",
        "source": "runtime_override",
        "is_upstream_default": False,
        "provider": provider,
        "model": model,
        "revision": revision,
        "args": copy.deepcopy(effective_args),
        "upstream_original": copy.deepcopy(upstream_original),
        "applied_at": list(APPLIED_AT),
        "api_key_source": key_source,
        "api_key_present": key_present,
        "code_commit": _git_head(),
        "applied_at_utc": datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z"),
        "file_patch": None,  # 不采用文件 patch；0001-judge-glm5.patch 只留档
    }
    _state = record
    return copy.deepcopy(record)


def require_judge_override() -> dict:
    """实验入口调用：没覆盖就直接失败，禁止静默落回上游默认 judge。"""
    if _state is None:
        raise JudgeOverrideError(
            "judge 未覆盖：必须先在入口调用 retail_lab.judge.apply_judge_override()，"
            "否则会静默使用上游默认 judge（gpt-5.4-mini-2026-03-17），"
            "导致 frozen.json 的 judge 记录与实际判定不一致。"
        )
    return copy.deepcopy(_state)


def judge_record() -> dict | None:
    """已生效的 judge 记录（未覆盖时 None），供 M0-4 `frozen.json` 使用。

    `prompt_sha256` 取**第一次 judge 调用**时的 system prompt 摘要（每次调用都
    一样）；还没有任何调用时为 None——不猜、不预先编 hash。
    """
    if _state is None:
        return None
    record = copy.deepcopy(_state)
    if _calls:
        record["prompt_sha256"] = _calls[0].get("system_prompt_sha256")
    else:
        record["prompt_sha256"] = None
    return record


def uninstall_generate_hook() -> None:
    """恢复原 `generate`（单测与一次性脚本收尾用）。"""
    global _original_generate
    import tau2.evaluator.evaluator_nl_assertions as evaluator

    if _original_generate is not None and getattr(
        evaluator.generate, "_retail_lab_hook", False
    ):
        evaluator.generate = _original_generate
    _original_generate = None


def reset_for_tests() -> None:
    """仅供单测恢复进程状态；业务代码不得调用。"""
    global _state
    uninstall_generate_hook()
    _state = None
    _calls.clear()
