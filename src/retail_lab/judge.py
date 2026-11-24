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
import subprocess
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# 默认值：PC-008 选定的 Bedrock GLM-5 网关（本地），统一给 Agent/User/Judge。
# `openai/` 前缀让 LiteLLM 走 OpenAI 兼容协议；`api_base` 由本模块塞进 args。
JUDGE_MODEL_DEFAULT = "openai/zai.glm-5"
JUDGE_BASE_URL_DEFAULT = "http://127.0.0.1:8787/v1"
JUDGE_ARGS_DEFAULT: dict = {"temperature": 0.0}

MODEL_ENV = "RETAIL_LAB_JUDGE_MODEL"
BASE_URL_ENV = "RETAIL_LAB_JUDGE_BASE_URL"
API_KEY_ENV = "OPENAI_API_KEY"  # LiteLLM 对 `openai/*` 读取的变量名

# 生效位置（写进 frozen.json，便于复核者直接定位）
APPLIED_AT = (
    "tau2.config.DEFAULT_LLM_NL_ASSERTIONS",
    "tau2.config.DEFAULT_LLM_NL_ASSERTIONS_ARGS",
    "tau2.evaluator.evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS",
    "tau2.evaluator.evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS_ARGS",
)


class JudgeOverrideError(RuntimeError):
    """judge 覆盖未生效却试图跑实验。"""


_state: dict | None = None


def _judge_modules():
    import tau2.config as config
    import tau2.evaluator.evaluator_nl_assertions as evaluator

    return config, evaluator


def _git_head() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except Exception:  # noqa: BLE001 - 记账字段，取不到就如实写 unknown
        return "unknown"


def apply_judge_override(
    model: str | None = None,
    args: dict | None = None,
    base_url: str | None = None,
) -> dict:
    """把 judge 常量换成 GLM-5 网关值，返回需写进 `frozen.json` 的记录。

    参数优先级：显式入参 > 环境变量 > 默认值。重复调用是幂等的，且**始终
    保留第一次看到的 `upstream_original`**（否则第二次调用会把 GLM-5 当成上游默认）。
    """
    global _state
    config, evaluator = _judge_modules()

    model = model or os.environ.get(MODEL_ENV) or JUDGE_MODEL_DEFAULT
    base_url = base_url or os.environ.get(BASE_URL_ENV) or JUDGE_BASE_URL_DEFAULT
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
    record = {
        "purpose": "nl_assertions",
        "source": "runtime_override",
        "is_upstream_default": False,
        "provider": provider,
        "model": model,
        "args": copy.deepcopy(effective_args),
        "upstream_original": copy.deepcopy(upstream_original),
        "applied_at": list(APPLIED_AT),
        "api_key_source": f"env:{API_KEY_ENV}",
        "api_key_present": bool(os.environ.get(API_KEY_ENV)),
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
    """已生效的 judge 记录（未覆盖时 None），供 M0-4 `frozen.json` 使用。"""
    return copy.deepcopy(_state) if _state is not None else None


def reset_for_tests() -> None:
    """仅供单测恢复进程状态；业务代码不得调用。"""
    global _state
    _state = None
