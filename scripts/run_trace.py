#!/usr/bin/env python
"""M0-4 ④：唯一的 trace 生产入口（in-process 直调 `run_simulation`）。

为什么不用 `tau2 run --benchmark text`：benchmark 模式强制 `workers>=1`
（`upstream/tau2-bench/src/tau2/runner/cli.py:284-296` → `batch.py:1074-1078`
→ `controller.py:375-389 _spawn_worker`），judge 调用发生在 worker 进程里，
父进程的 `judge_calls()` 收不到，`judge_call` / `cost_by_role.judge` 会静默为空
（`docs/DESIGN.md` §5.11）。这里在**一个进程**内构建 orchestrator、跑
`run_simulation`、立刻把记录写盘，然后自校验。

两阶段（DESIGN §5.6）：
1. 跑之前写 `frozen.json`（`finish=null`）——配置在此刻冻结，事后不可改；
2. 跑完写 `trace.jsonl`，回填 run 级 `trace_sha256`，再把 `finish` 补回
   `frozen.json`（只动 `finish` 块）。

用法（5 条 Smoke 标定）：`python scripts/run_trace.py --exp-id m0-calib --group calibration --task-ids 3 46 67 76 99 --allow-partial`
单条 sanity：`python scripts/run_trace.py --exp-id m0-calib-task3 --group calibration --task-ids 3 --allow-partial`
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab import judge as judge_mod  # noqa: E402
from retail_lab.trace import (  # noqa: E402
    HASH_SPEC,
    SCHEMA_VERSION,
    canonical_json,
    compute_frozen_sha256,
    compute_trace_sha256,
    sha256_canonical,
    sha256_text,
)
from retail_lab.upstream import UPSTREAM_DIR, ensure_locked  # noqa: E402
from retail_lab.agents import ENHANCED_AGENT_NAME, register_all  # noqa: E402
from retail_lab.agents.features import (  # noqa: E402
    available_feature_groups,
    load_feature_config,
    validate_feature_config,
)

DEFAULT_SUBSET = "retail_50"
PRICING_PATH = REPO_ROOT / "configs" / "pricing.yaml"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _git(rev_args: list[str], cwd: Path) -> str:
    try:
        out = subprocess.run(
            ["git", *rev_args], cwd=cwd, capture_output=True, text=True, check=True
        )
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:  # pragma: no cover
        return f"unknown({type(exc).__name__})"
    return out.stdout.strip()


# --------------------------------------------------------------------------- #
# 价目表
# --------------------------------------------------------------------------- #


def load_pricing(path: Path = PRICING_PATH) -> dict:
    """读 `configs/pricing.yaml`（唯一成本来源，DESIGN §5.6）。"""
    import yaml

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["file_sha256"] = sha256_text(path.read_bytes().decode("utf-8"))
    return data


def price_of(pricing: dict, role: str) -> dict | None:
    roles = pricing.get("roles") or {}
    entry = roles.get(role) or {}
    model_id = entry.get("model")
    models = pricing.get("models") or {}
    if model_id is None or model_id not in models:
        return None
    model = models[model_id]
    if "input_per_1m" not in model or "output_per_1m" not in model:
        return None
    price = {
        "input_per_1m": float(model["input_per_1m"]),
        "output_per_1m": float(model["output_per_1m"]),
    }
    # 缓存单价可选：有就分账，没有就由 message_cost 退回 input 全价（上界）。
    for key in ("cache_read_per_1m", "cache_write_per_1m"):
        if model.get(key) is not None:
            price[key] = float(model[key])
    return price


def _model_id_for_pricing(llm_model: str) -> str:
    """去掉 LiteLLM provider 前缀：`openai/global.moonshotai.kimi-k3` → `global.moonshotai.kimi-k3`。"""
    model = (llm_model or "").strip()
    return model.split("/", 1)[1] if "/" in model else model


def _role_pricing_model(pricing: dict, role: str) -> str | None:
    entry = (pricing.get("roles") or {}).get(role) or {}
    model = entry.get("model")
    return str(model) if model else None


def enforce_pricing_coverage(pricing: dict, role_models: dict[str, str | None]) -> None:
    """启动前 fail-closed：价目表必须覆盖本次实际模型，且与 roles 映射一致。

    背景（ADR-0015）：2026-11-26 的 A1 smoke 里 agent 实际是 Kimi K3，但
    `roles.agent.model` 仍映射 `zai.glm-5`，于是 token 被按 GLM-5 单价记账
    （$0.5323），静默产生了错误的预算数字。宁可拒绝运行，也不静默用别家单价。
    """
    problems: list[str] = []
    models = pricing.get("models") or {}
    for role, llm_model in role_models.items():
        actual = _model_id_for_pricing(llm_model or "")
        mapped = _role_pricing_model(pricing, role)
        if mapped is None:
            problems.append(f"{role}: roles.{role}.model 缺失（实际模型 {actual or 'N/A'}）")
            continue
        if mapped != actual:
            problems.append(
                f"{role}: 实际模型 {actual or 'N/A'} ≠ roles.{role}.model {mapped}"
            )
            continue
        entry = models.get(mapped)
        if not isinstance(entry, dict) or not {
            "input_per_1m",
            "output_per_1m",
        }.issubset(entry):
            problems.append(f"{role}: 模型 {mapped} 在 models 中缺 input_per_1m/output_per_1m")
    if problems:
        raise SystemExit(
            "价目表与本次模型不一致，拒绝运行（避免静默按别家单价记账）：\n  - "
            + "\n  - ".join(problems)
            + f"\n  价目版本：{pricing.get('version')}；先补 configs/pricing.yaml 并升 version（ADR-0015）。"
        )


def message_cost(
    pricing: dict,
    role: str,
    input_tokens: int | None,
    output_tokens: int | None,
    cached_input_tokens: int | None = None,
    cache_write_input_tokens: int | None = None,
) -> float | None:
    """`tokens × 价目`；缺 token 或价目 ⇒ None（**不填 0**，DESIGN §5.8）。

    input 三段分账（ADR-0017）：`input_tokens` 含 cache read 与 cache write 部分：
        (input − cached − write) × input
        + cached × cache_read
        + write × cache_write
        + output × output
    价目未给对应 cache 单价时退回 input 全价（上界估计，不静默当 0）。
    若 cached + write 超过 input，先保 cached，再按剩余截断 write（不让负 uncached）。
    """
    if input_tokens is None or output_tokens is None:
        return None
    price = price_of(pricing, role)
    if price is None:
        return None
    total_input = max(int(input_tokens), 0)
    cached = 0 if cached_input_tokens is None else max(int(cached_input_tokens), 0)
    cached = min(cached, total_input)
    write = 0 if cache_write_input_tokens is None else max(int(cache_write_input_tokens), 0)
    write = min(write, total_input - cached)
    uncached = total_input - cached - write
    # 缺对应 cache 单价时退回「该模型已知单价的最大值」：保守近似，但不是严格上界
    # （若真实 write 单价更高，仍会低估）。缺价目的模型必须先补 pricing 再跑。
    known_prices = [
        value
        for value in (
            price["input_per_1m"],
            price.get("cache_read_per_1m"),
            price.get("cache_write_per_1m"),
        )
        if value is not None
    ]
    fallback_price = max(known_prices)
    cache_read_price = price.get("cache_read_per_1m")
    if cache_read_price is None:
        cache_read_price = fallback_price
    cache_write_price = price.get("cache_write_per_1m")
    if cache_write_price is None:
        cache_write_price = fallback_price
    return (
        uncached / 1e6 * price["input_per_1m"]
        + cached / 1e6 * cache_read_price
        + write / 1e6 * cache_write_price
        + output_tokens / 1e6 * price["output_per_1m"]
    )


# --------------------------------------------------------------------------- #
# frozen.json（阶段一）
# --------------------------------------------------------------------------- #


POLICY_PATH = UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "policy.md"
FX_PATH = REPO_ROOT / "configs" / "fx.yaml"


def _project_status() -> dict:
    """`git status` 指纹：区分「只动了未跟踪文档」与「跑了未提交代码」。

    排除 `experiments/**`：实验产物按 ADR-0009 只入库 frozen.json，trace 不提交，
    它们的出现/改动不代表代码未提交（否则每次跑完 run 都等于「脏树」）。
    """
    args = ["status", "--porcelain", "--", ".", ":(exclude)experiments/**"]
    text = _git(args, REPO_ROOT)
    lines = sorted(line for line in text.splitlines() if line.strip())
    return {
        "project_dirty": bool(lines),
        "project_status_sha256": sha256_text("\n".join(lines)),
        "project_status_excluded": ["experiments/**"],
        "project_status_n": len(lines),
    }


def _agent_prompt_sha256(policy_path: Path = POLICY_PATH) -> str:
    """上游 agent system prompt 的 sha256（domain policy + 固定指令）。

    prompt 由 `upstream/tau2-bench/src/tau2/agent/llm_agent.py:89-92` 的
    `SYSTEM_PROMPT.format(domain_policy=…, agent_instruction=AGENT_INSTRUCTION)`
    决定，domain policy 在冻结时就能读到，所以这里能采到真实值。
    采不到（缺文件/上游改签名）时返回 `N/A：…`，**不留裸 null**。
    """
    try:
        from tau2.agent.llm_agent import AGENT_INSTRUCTION
        from tau2.agent.llm_agent import SYSTEM_PROMPT as AGENT_SYSTEM_PROMPT

        policy = policy_path.read_text(encoding="utf-8")
        return sha256_text(
            AGENT_SYSTEM_PROMPT.format(domain_policy=policy, agent_instruction=AGENT_INSTRUCTION)
        )
    except Exception as exc:  # pragma: no cover - 防御式，正常路径可构造
        return f"N/A：无法构造 agent system prompt（{type(exc).__name__}: {exc}）"


USER_SIMULATOR_SOURCE = UPSTREAM_DIR / "src" / "tau2" / "user" / "user_simulator.py"
USER_GUIDELINES_SOURCE = UPSTREAM_DIR / "src" / "tau2" / "user" / "guidelines.py"


def _user_prompt_sha256(
    task_ids: list[str], tasks_bytes: bytes
) -> tuple[str, dict, dict]:
    """user simulator prompt 按两段记录（Chief m02137 收口）。

    user simulator 的 system prompt 由任务指令插值生成
    （`upstream/tau2-bench/src/tau2/user/user_simulator.py:29 SYSTEM_PROMPT` +
    `:40 build_user_system_prompt(instructions=…)`），run 级没有唯一整份值，
    因此拆成两段：模板文件 sha256 + 每个 task 的 `user_scenario.instructions`
    canonical sha256。任一段取不到时显式写 N/A 与原因，不留裸 null、不编造。

    M1-0 MINOR-5（Reviewer）：user system prompt 还引用 `tau2/user/guidelines.py`，
    只 hash 模板 + instructions 会漏掉它，故把该文件 sha256 并列记进
    `prompt_sha256_files`。
    """
    files: dict[str, str] = {}
    for name, path in (
        ("user_simulator.py", USER_SIMULATOR_SOURCE),
        ("guidelines.py", USER_GUIDELINES_SOURCE),
    ):
        try:
            files[name] = sha256_text(path.read_text(encoding="utf-8"))
        except OSError as exc:  # pragma: no cover - 上游缺文件是环境错误
            files[name] = f"N/A：读不到 {name}（{type(exc).__name__}: {exc}）"
    template_sha = files["user_simulator.py"]

    by_task: dict[str, str] = {}
    index: dict[str, Any] = {}
    try:
        for task in json.loads(tasks_bytes.decode("utf-8")):
            index[str(task.get("id"))] = task
    except (ValueError, AttributeError) as exc:  # pragma: no cover - 防御式
        index = {}
        parse_error = f"N/A：tasks.json 解析失败（{type(exc).__name__}: {exc}）"
    else:
        parse_error = None
    for task_id in task_ids:
        if parse_error is not None:
            by_task[str(task_id)] = parse_error
            continue
        task = index.get(str(task_id)) or {}
        instructions = (task.get("user_scenario") or {}).get("instructions")
        by_task[str(task_id)] = (
            sha256_canonical(instructions)
            if instructions is not None
            else "N/A：该 task 无 user_scenario.instructions"
        )
    return template_sha, by_task, files


def _role_defaults(role: str) -> dict:
    """上游默认实现、模型与采样参数（`upstream/tau2-bench/src/tau2/config.py:28-35`）。

    M1-0 MINOR-3（Reviewer）：`is_upstream_default` 的语义是「实现 + 模型 + 参数
    全部沿用上游默认」，所以默认 args 也要在这里给出，供比较用。
    """
    from tau2.config import (
        DEFAULT_LLM_AGENT,
        DEFAULT_LLM_ARGS_AGENT,
        DEFAULT_LLM_ARGS_USER,
        DEFAULT_LLM_USER,
    )

    if role == "agent":
        return {
            "implementation": "llm_agent",
            "model": DEFAULT_LLM_AGENT,
            "args": dict(DEFAULT_LLM_ARGS_AGENT),
        }
    return {
        "implementation": "user_simulator",
        "model": DEFAULT_LLM_USER,
        "args": dict(DEFAULT_LLM_ARGS_USER),
    }


def _args_are_default(
    temperature: float | None,
    reasoning_effort: str | None,
    defaults: dict,
) -> bool:
    """采样参数是否全部落回上游默认（`null` 视为「没显式改」，算默认）。"""
    if temperature is not None and temperature != defaults.get("temperature"):
        return False
    if reasoning_effort is not None and reasoning_effort != defaults.get("reasoning_effort"):
        return False
    return True


def build_frozen(
    *,
    exp_id: str,
    group: str,
    mode: str,
    task_ids: list[str],
    task_split: str,
    task_set_path: Path,
    seed: int | None,
    num_trials: int,
    max_steps: int,
    max_errors: int = 10,
    pricing: dict,
    agent_impl: str,
    llm_agent: str,
    llm_user: str,
    budget: dict | None = None,
    batch_budget: dict | None = None,
    fx: dict | None = None,
    cap_cny: float | None = None,
    approved_by: str | None = None,
    approved_at: str | None = None,
    budget_scope: str | None = None,
    agent_temperature: float | None = None,
    agent_reasoning_effort: str | None = None,
    agent_api_base: str | None = None,
    user_api_base: str | None = None,
    gateway_key_source: str | None = None,
    gateway_region: dict | None = None,
    agent_max_tokens: int | None = None,
    user_max_tokens: int | None = None,
    judge_max_tokens: int | None = None,
    agent_features: dict | None = None,
    run_argv: list[str] | None = None,
    policy_path: Path = POLICY_PATH,
) -> dict:
    upstream_commit = _git(["rev-parse", "HEAD"], UPSTREAM_DIR)
    project = _project_status()
    tasks_bytes = task_set_path.read_bytes()
    judge_record = judge_mod.judge_record()
    if judge_record is None:  # 未覆盖 judge 就拒绝写 frozen，避免静默用上游默认
        raise SystemExit("judge 未覆盖：先 apply_judge_override()（见 ADR-0008）")
    # M1-6 复审 MAJOR-2：judge 也要有 region / max_tokens 证据。judge 目前不传
    # max_tokens（沿用上游默认），如实记 provider_default，不补 0、不猜值。
    judge_record = dict(judge_record)
    judge_record["retry_policy"] = judge_mod.retry_policy()
    judge_record.setdefault("region", (gateway_region or {}).get("region"))
    judge_record.setdefault("region_source", (gateway_region or {}).get("source"))
    if judge_max_tokens is not None:
        judge_record["max_tokens"] = judge_max_tokens
        judge_record["max_tokens_source"] = "cli:--judge-max-tokens"
    else:
        judge_record.setdefault(
            "max_tokens", (judge_record.get("args") or {}).get("max_tokens")
        )
        judge_record.setdefault(
            "max_tokens_source",
            "cli:--judge-max-tokens"
            if judge_record.get("max_tokens") is not None
            else "provider_default",
        )
    agent_default = _role_defaults("agent")
    user_default = _role_defaults("user_simulator")
    user_prompt_template, user_prompt_by_task, user_prompt_files = _user_prompt_sha256(
        task_ids, tasks_bytes
    )
    # MINOR-4：只有上游 llm_agent 实现的 prompt 才是「上游 agent system prompt」；
    # B/C/D 组换实现后，把上游 prompt 的 hash 挂上去会误导核对，显式写 N/A。
    agent_is_upstream_impl = agent_impl == agent_default["implementation"]
    agent_prompt_sha = (
        _agent_prompt_sha256(policy_path)
        if agent_is_upstream_impl
        else f"N/A：非上游 agent 实现（{agent_impl}）"
    )
    # 证据可复现（M1-0 第 6 条）：command 必须是可原样执行的完整命令，
    # 所以补上解释器与 argv[0]（脚本路径）；argv[0] 缺失会让 command 无法重放。
    actual_argv = list(sys.argv) if run_argv is None else list(run_argv)
    run_command = shlex.join(["python", *actual_argv])
    budget_block = budget if budget is not None else build_budget(
        fx=fx or load_fx(),
        cap_cny=cap_cny,
        approved_by=approved_by,
        approved_at=approved_at,
        scope=budget_scope,
    )
    if batch_budget is not None:
        budget_block = dict(budget_block)
        budget_block["batch"] = batch_budget
    return {
        "exp_id": exp_id,
        "group": group,
        "mode": mode,
        "created_at": _now(),
        "upstream": {
            "repo": "https://github.com/sierra-research/tau2-bench",
            "commit": upstream_commit,
            "version": _upstream_version(),
            # 这是上游 HEAD 的提交时间，不是本地 clone 时间（旧名 clone_date 有歧义）
            "commit_committed_at": _git(["log", "-1", "--format=%cI"], UPSTREAM_DIR),
            "dirty": False,
        },
        "code": {
            "project_commit": _git(["rev-parse", "HEAD"], REPO_ROOT),
            **project,
        },
        # is_upstream_default 的语义（DESIGN §5.6，Chief m02075 裁决）：
        # 「该角色的实现、模型与参数是否**全部**沿用上游默认」。本项目的 agent/user
        # 都换成了网关 GLM-5，所以是 false，并补 upstream_original 记上游默认值。
        # judge 侧同名键同一语义（只换模型也是 false）。
        "agent": {
            "implementation": agent_impl,
            "provider": llm_agent.split("/")[0] if "/" in llm_agent else "unknown",
            "model": llm_agent,
            "revision": "unknown",
            "temperature": agent_temperature,
            "reasoning_effort": agent_reasoning_effort,
            "max_tokens": agent_max_tokens,
            "max_tokens_source": (
                "cli:--agent-max-tokens" if agent_max_tokens is not None else "provider_default"
            ),
            "region": (gateway_region or {}).get("region"),
            "region_source": (gateway_region or {}).get("source"),
            "api_base": agent_api_base,
            "prompt_sha256": agent_prompt_sha,
            "prompt_sha256_scope": (
                "上游 agent system prompt（domain policy + 固定指令）"
                if agent_is_upstream_impl
                else f"N/A：{agent_impl} 不是上游 agent 实现，未采其 prompt"
            ),
            "is_upstream_default": (
                agent_is_upstream_impl
                and llm_agent == agent_default["model"]
                and _args_are_default(
                    agent_temperature, agent_reasoning_effort, agent_default["args"]
                )
            ),
            "upstream_original": dict(agent_default),
            "patch_sha256": None,
        },
        "agent_features": agent_features,
        "user_simulator": {
            "implementation": "user_simulator",
            "provider": llm_user.split("/")[0] if "/" in llm_user else "unknown",
            "model": llm_user,
            "revision": "unknown",
            "temperature": None,
            "reasoning_effort": None,
            "max_tokens": user_max_tokens,
            "max_tokens_source": (
                "cli:--user-max-tokens" if user_max_tokens is not None else "provider_default"
            ),
            "region": (gateway_region or {}).get("region"),
            "region_source": (gateway_region or {}).get("source"),
            "api_base": user_api_base,
            "prompt_sha256": user_prompt_template,
            "prompt_sha256_by_task": user_prompt_by_task,
            "prompt_sha256_files": user_prompt_files,
            "prompt_sha256_scope": (
                "模板文件 sha256（upstream/tau2-bench/src/tau2/user/user_simulator.py:29 "
                "SYSTEM_PROMPT + :40 build_user_system_prompt）；逐任务 instructions 见 "
                "prompt_sha256_by_task"
            ),
            "is_upstream_default": llm_user == user_default["model"],
            "upstream_original": dict(user_default),
            "patch_sha256": None,
        },
        "judges": {"nl_assertions": judge_record},
        "tasks": {
            "split": task_split,
            "task_ids": task_ids,
            "n": len(task_ids),
            "task_ids_sha256": sha256_canonical(task_ids),
            "tasks_sha256": sha256_text(tasks_bytes.decode("utf-8")),
        },
        # 证据可复现（M1-0 第 6 条，Chief m02137）：把实际 argv 落进 frozen，
        # 每个 run 的证据都能逐字重放，不靠文档里的命令模板。
        "run": {
            "argv": actual_argv,
            "command": run_command,
            "cwd": str(Path.cwd()),
            "python": sys.version.split()[0],
            # M1-2 ①：本入口固定单进程串行（in-process），等价于 `--workers 0`；
            # 显式落盘，便于事后核对「没有多进程 worker 分叉」。
            "workers": 0,
            "execution": "in-process sequential",
            # 只记变量名，不落 key 值；非 openai 路由为 None。
            "gateway_key_source": gateway_key_source,
        },
        "seed": seed,
        "num_trials": num_trials,
        "max_steps": max_steps,
        "max_errors": max_errors,
        "budget": budget_block,
        "pricing": {
            "version": pricing["version"],
            "file_sha256": pricing["file_sha256"],
            "effective_date": pricing.get("effective_date"),
        },
    }


def load_fx(path: Path = FX_PATH) -> dict:
    """读 `configs/fx.yaml`（汇率唯一来源，Chief m02137）；附版本与文件 sha256。"""
    import yaml

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["file_sha256"] = sha256_text(path.read_bytes().decode("utf-8"))
    return data


def build_budget(
    *,
    fx: dict,
    cap_cny: float | None,
    approved_by: str | None,
    approved_at: str | None = None,
    scope: str | None = None,
) -> dict:
    """M0 预算块（Chief m02075 MINOR-1 / m02137）。

    上限**不**由脚本常量决定：必须由调用方（用户批准后的 run 配置）通过
    `--budget-cap-cny` 传入；汇率从 `configs/fx.yaml` 读，frozen 只引用它的版本号。
    未传上限时如实记 null，不替用户设限。

    M1-0 MINOR-1（Reviewer）：`scope` 与 `approved_at` 也不能写死 M0 口径，
    由调用方按当次 run 传入；两者都没传时如实记 null。
    """
    rate = float(fx["fx_cny_per_usd"])
    cap_usd = round(cap_cny / rate, 2) if cap_cny is not None else None
    return {
        "approved_by": approved_by,
        "approved_at": approved_at,
        "scope": scope,
        "cap_amount": cap_cny,
        "cap_currency": "CNY",
        "cap_usd": cap_usd,
        "fx": {
            "version": fx.get("version"),
            "file_sha256": fx.get("file_sha256"),
            "as_of": fx.get("as_of"),
            "fx_cny_per_usd": rate,
            "source": fx.get("source"),
        },
    }


class BatchBudgetError(ValueError):
    """聚合预算闸门拒绝本次 run（对应 exit 2，不产生任何 run 产物）。"""


def load_batch_plan(path: Path) -> dict:
    """读批次预算计划（YAML/JSON）。

    格式（`total_cap_usd` 与 `groups` 为必填）::

        batch_id: m2-6-loo
        total_cap_usd: 7.6
        groups:
          B4_minus_dynamic_context: 4.00
          B4_minus_skills: 4.47

    `ledger_path`（可选）覆盖默认台账路径：同目录下 `<plan 文件名>.ledger.json`。
    """
    import yaml

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise BatchBudgetError(f"读取 batch plan 失败：{path}：{exc}") from exc
    if not isinstance(data, dict):
        raise BatchBudgetError(f"batch plan 必须是映射：{path}")
    return data


def validate_batch_plan(
    plan: dict, *, group: str, run_cap_usd: float | None
) -> dict:
    """启动前校验聚合上限：各组分项 cap 之和不得超总 cap（复核 51-2 的根因）。

    返回写进 frozen.budget.batch 的可复现记录；不合法抛 `BatchBudgetError`。
    只校验、不跑任何模型调用。
    """
    total = plan.get("total_cap_usd")
    if isinstance(total, bool) or not isinstance(total, (int, float)) or total <= 0:
        raise BatchBudgetError(f"total_cap_usd 必须是正数，实际 {total!r}")
    raw_groups = plan.get("groups")
    if not isinstance(raw_groups, dict) or not raw_groups:
        raise BatchBudgetError("groups 必须是非空映射：{组名: cap_usd}")
    caps: dict[str, float] = {}
    for name, cap in raw_groups.items():
        if isinstance(cap, bool) or not isinstance(cap, (int, float)) or cap <= 0:
            raise BatchBudgetError(f"组 {name} 的 cap 必须是正数，实际 {cap!r}")
        caps[str(name)] = float(cap)
    if group not in caps:
        raise BatchBudgetError(f"当前组 {group} 不在 batch plan 中（{', '.join(caps)}）")
    sum_caps = round(sum(caps.values()), 6)
    if sum_caps > float(total) + 1e-9:
        raise BatchBudgetError(
            f"各组 cap 之和 ${sum_caps:.4f} > 总 cap ${float(total):.4f}，拒绝启动"
        )
    if run_cap_usd is not None and run_cap_usd > caps[group] + 1e-9:
        raise BatchBudgetError(
            f"本次 run 的 cap ${run_cap_usd:.4f} > plan 给 {group} 的 cap "
            f"${caps[group]:.4f}，拒绝启动"
        )
    return {
        "batch_id": plan.get("batch_id"),
        "total_cap_usd": float(total),
        "per_group_caps": caps,
        "sum_group_caps_usd": sum_caps,
        "current_group": group,
        "current_group_cap_usd": caps[group],
        "check": {
            "ok": True,
            "rule": "sum(per_group_caps) <= total_cap_usd 且 run cap <= 本组 cap",
            "checked_at": _now(),
        },
    }


def batch_ledger_path(plan_path: Path, plan: dict) -> Path:
    custom = plan.get("ledger_path")
    if custom:
        candidate = Path(str(custom))
        return candidate if candidate.is_absolute() else plan_path.parent / candidate
    return plan_path.with_suffix(".ledger.json")


def load_batch_ledger(path: Path) -> dict:
    """读批次台账；不存在视为空。格式不自洽直接拒绝，不猜。"""
    if not path.exists():
        return {"batch_id": None, "runs": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BatchBudgetError(f"读取 batch 台账失败：{path}：{exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("runs"), list):
        raise BatchBudgetError(f"batch 台账格式不合法：{path}")
    return data


def prior_spent_usd(ledger: dict) -> float:
    """台账里已完成 run 的累计花费（USD）。缺失/非数值按格式错误处理。"""
    total = 0.0
    for entry in ledger.get("runs", []):
        spent = entry.get("spent_usd") if isinstance(entry, dict) else None
        if isinstance(spent, bool) or not isinstance(spent, (int, float)):
            raise BatchBudgetError(f"台账记录缺少可累加的 spent_usd：{entry!r}")
        total += float(spent)
    return round(total, 6)


def record_batch_run(
    path: Path,
    *,
    batch_id: str | None,
    group: str,
    run_id: str,
    spent_usd: float,
    trace_sha256: str | None,
) -> None:
    """把本次 run 的实际花费记入批次台账（原子替换，硬杀最多丢本次一条）。"""
    ledger = load_batch_ledger(path)
    if ledger.get("batch_id") not in (None, batch_id):
        raise BatchBudgetError(
            f"台账 batch_id={ledger.get('batch_id')!r} 与 plan={batch_id!r} 不一致"
        )
    runs = [r for r in ledger.get("runs", []) if r.get("run_id") != run_id]
    runs.append(
        {
            "run_id": run_id,
            "group": group,
            "spent_usd": round(float(spent_usd), 6),
            "trace_sha256": trace_sha256,
            "at": _now(),
        }
    )
    payload = {"batch_id": batch_id, "runs": runs}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def budget_stop_reason(
    *,
    spent_cny_value: float,
    cap_cny: float | None,
    batch_total_cap_usd: float | None,
    batch_prior_usd: float,
    fx_cny_per_usd: float,
) -> str | None:
    """返回本次 cell 结算后应停的原因：`single`（单组上限）/`batch`（批次累计）/None。"""
    if cap_cny is not None and spent_cny_value > cap_cny:
        return "single"
    if batch_total_cap_usd is not None:
        spent_batch_usd = batch_prior_usd + spent_cny_value / fx_cny_per_usd
        if spent_batch_usd > batch_total_cap_usd:
            return "batch"
    return None


def _upstream_version() -> str:
    try:
        from importlib.metadata import version

        return version("tau2")
    except Exception:  # pragma: no cover
        return "unknown"


def write_frozen(path: Path, frozen: dict) -> None:
    payload = {"frozen": frozen, "frozen_sha256": compute_frozen_sha256(frozen), "finish": None}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def finish_frozen(path: Path, *, trace_sha256: str, n_records: int, counters: dict) -> None:
    """阶段二：只补 `finish`，`frozen` 与 `frozen_sha256` 不动（DESIGN §5.6）。"""
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["finish"] = {
        "finished_at": _now(),
        "trace_sha256": trace_sha256,
        "verdicts_sha256": None,
        "n_records": n_records,
        **counters,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# 记录转换
# --------------------------------------------------------------------------- #


def _usage_of(message: Any) -> dict:
    raw = getattr(message, "usage", None) or {}
    raw_data = getattr(message, "raw_data", None) or {}
    details = (raw_data.get("usage") or {}).get("prompt_tokens_details") or {}
    cached = None
    cache_write = None
    if isinstance(details, dict):
        cached = details.get("cached_tokens")
        cache_write = details.get("cache_write_tokens")
    return {
        "input_tokens": raw.get("prompt_tokens"),
        "output_tokens": raw.get("completion_tokens"),
        "cached_input_tokens": cached,
        "cache_write_input_tokens": cache_write,
    }


def _usage_from_response(reply: Any) -> tuple[dict, dict | None]:
    """LiteLLM `ModelResponse` → 与 trace 同口径的 usage；失败 cell 记账用。"""
    data: dict = {}
    try:
        if hasattr(reply, "model_dump"):
            data = reply.model_dump() or {}
    except Exception:  # noqa: BLE001 - 记账失败不应影响主流程
        data = {}
    raw = data.get("usage") or {}
    details = raw.get("prompt_tokens_details") or {}
    cached = details.get("cached_tokens") if isinstance(details, dict) else None
    cache_write = details.get("cache_write_tokens") if isinstance(details, dict) else None
    return (
        {
            "input_tokens": raw.get("prompt_tokens"),
            "output_tokens": raw.get("completion_tokens"),
            "cached_input_tokens": cached,
            "cache_write_input_tokens": cache_write,
        },
        raw or None,
    )


def _role_of_model(model: Any, *, agent_model: str | None, user_model: str | None) -> str | None:
    base = _model_basename(str(model or ""))
    if agent_model and base == _model_basename(agent_model):
        return "agent"
    if user_model and base == _model_basename(user_model):
        return "user_simulator"
    return None


def _tool_calls_of(message: Any) -> list[dict] | None:
    calls = getattr(message, "tool_calls", None)
    if not calls:
        return None
    out = []
    for call in calls:
        out.append(
            {
                "id": call.id,
                "name": call.name,
                "arguments": getattr(call, "arguments", None),
                "requestor": getattr(call, "requestor", "assistant"),
            }
        )
    return out


def _model_basename(model: str) -> str:
    return model.split("/", 1)[1] if "/" in model else model


def _take_gateway(
    pending: list[dict], *, actor_model: str | None
) -> dict | None:
    """按模型名取这次消息对应的网关回显头；同模型多角色时按调用顺序消费。"""
    if not actor_model:
        return None
    wanted = _model_basename(actor_model)
    for index, call in enumerate(pending):
        if _model_basename(str(call.get("model") or "")) == wanted:
            return pending.pop(index).get("gateway")
    return None


def message_records(
    run: Any,
    *,
    task_id: str,
    trial: int,
    pricing: dict,
    gateway_calls: list[dict] | None = None,
    agent_model: str | None = None,
    user_model: str | None = None,
) -> list[dict]:
    """上游 `SimulationRun.get_messages()` → `message` 记录（§5.5.2）。

    `gateway_calls` 是本次 simulation 内 `litellm.completion` 的网关回显头（按调用
    顺序）；agent/user 消息各取自己的模型对应的下一次调用。judge 调用在会话结束后
    才发生，另有 `judge_call.gateway` 链，不在 message 上重复。
    """
    records: list[dict] = []
    pending = list(gateway_calls or [])
    for turn_idx, message in enumerate(run.get_messages()):
        role = getattr(message, "role", None)
        if role == "assistant":
            actor, cost_role = "agent", "agent"
        elif role == "user":
            actor, cost_role = "user_simulator", "user_simulator"
        else:
            actor, cost_role = "environment", None
        usage = _usage_of(message)
        cost = None
        if cost_role is not None:
            cost = message_cost(
                pricing,
                cost_role,
                usage["input_tokens"],
                usage["output_tokens"],
                usage["cached_input_tokens"],
                usage["cache_write_input_tokens"],
            )
        gateway = None
        # Reviewer m01235：任务开场的 user 消息是静态注入、没有模型调用，不能消费
        # gateway 头；只有带 usage 的真实模型消息才按调用顺序取（同模型多角色也不串）。
        has_usage = any(value is not None for value in usage.values())
        if has_usage and actor == "agent":
            gateway = _take_gateway(pending, actor_model=agent_model)
        elif has_usage and actor == "user_simulator":
            gateway = _take_gateway(pending, actor_model=user_model)
        record = {
            "record_kind": "message",
            "task_id": task_id,
            "trial": trial,
            "turn_idx": turn_idx,
            "role": role,
            "actor": actor,
            "content": getattr(message, "content", None),
            "tool_calls": _tool_calls_of(message),
            "tool_call_id": getattr(message, "id", None) if role == "tool" else None,
            "tool_error": getattr(message, "error", None) if role == "tool" else None,
            "execution_status": getattr(message, "execution_status", None) if role == "tool" else None,
            "usage": usage if any(v is not None for v in usage.values()) else None,
            "usage_raw": (getattr(message, "raw_data", None) or {}).get("usage") or None,
            "generation_time_seconds": getattr(message, "generation_time_seconds", None),
            "timestamp": getattr(message, "timestamp", None),
            "cost_usd": cost,
            "upstream_cost_usd": getattr(message, "cost", None) if cost_role else None,
            "price_table_version": pricing["version"] if cost is not None else None,
            "gateway": gateway,
        }
        if role == "assistant":
            features = (getattr(message, "raw_data", None) or {}).get(
                "retail_lab_features"
            )
            if features:
                record["features"] = features
        records.append(record)
    return records


def judge_call_records(
    calls: list[dict],
    *,
    task_id: str,
    trial: int,
    pricing: dict,
    start_index: int = 0,
) -> list[dict]:
    """`judge.judge_calls()` 的增量切片 → `judge_call` 记录（§5.5.3）。"""
    records = []
    for offset, call in enumerate(calls):
        input_tokens = call.get("prompt_tokens")
        output_tokens = call.get("completion_tokens")
        cost = message_cost(
            pricing,
            "judge",
            input_tokens,
            output_tokens,
            call.get("cached_tokens"),
            call.get("cache_write_tokens"),
        )
        records.append(
            {
                "record_kind": "judge_call",
                "task_id": task_id,
                "trial": trial,
                "call_id": f"call-{start_index + offset}",
                "purpose": "nl_assertions",
                "provider": judge_mod.provider_of(call.get("requested_model")),
                "model": call.get("requested_model") or judge_mod.JUDGE_MODEL_DEFAULT,
                "revision": judge_mod.revision(),
                "temperature": call.get("temperature"),
                "reasoning_effort": call.get("reasoning_effort"),
                "max_tokens": call.get("max_tokens"),
                "prompt_sha256": call.get("prompt_sha256") or call.get("system_prompt_sha256"),
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cached_input_tokens": call.get("cached_tokens"),
                "cache_write_input_tokens": call.get("cache_write_tokens"),
                "cost_usd": cost,
                "upstream_cost_usd": call.get("upstream_cost_usd"),
                "price_table_version": pricing["version"] if cost is not None else None,
                "latency_ms": None,
                "response_sha256": call.get("response_sha256"),
                "attempt": call.get("attempt"),
                "gateway": call.get("gateway"),
                "judge_retry": call.get("judge_retry"),
                "json_valid": call.get("json_valid"),
                "retry_reason": call.get("retry_reason"),
            }
        )
    return records


def assertion_records(
    run: Any,
    *,
    task: Any,
    task_id: str,
    trial: int,
    call_id: str | None,
    prompt_sha256: str | None,
) -> tuple[list[dict], list[dict]]:
    """`reward_info.nl_assertions` → `assertion_eval` + 缺失断言 `error`（§5.5.4 位置映射）。"""
    # 只有真正进入评估（终止原因 agent_stop/user_stop 且 RewardInfo 存在）
    # 才谈 judge 回显条数；MAX_STEPS / TOO_MANY_ERRORS 等未评估 cell 即使
    # 带 RewardInfo（nl_assertions 为空）也由 reward/error 记录覆盖，不能
    # 误报成 judge_missing_assertion（Reviewer 复核 18 MINOR-5、复核 42 MAJOR）。
    if run.reward_info is None:
        return [], []
    if _termination_value(run) not in ("agent_stop", "user_stop"):
        return [], []
    assertions = list(getattr(task.evaluation_criteria, "nl_assertions", None) or [])
    checks = list((getattr(run.reward_info, "nl_assertions", None) or []) if run.reward_info else [])
    judge_triple = {
        "provider": judge_mod.provider_of(judge_mod.JUDGE_MODEL_DEFAULT),
        "model": judge_mod.JUDGE_MODEL_DEFAULT,
        "revision": judge_mod.revision(),
    }
    records: list[dict] = []
    for index, check in enumerate(checks[: len(assertions)]):
        text = assertions[index]
        records.append(
            {
                "record_kind": "assertion_eval",
                "task_id": task_id,
                "trial": trial,
                "assertion_index": index,
                "assertion_text": text,
                "assertion_text_sha256": sha256_text(text),
                "met": bool(check.met),
                "justification": check.justification or "",
                "judge": judge_triple,
                "prompt_sha256": prompt_sha256 or "",
                "verdict_source": "judge",
            }
        )
    missing = list(range(len(checks), len(assertions)))
    errors: list[dict] = []
    if missing:
        errors.append(
            {
                "record_kind": "error",
                "kind": "judge_missing_assertion",
                "termination_reason": None,
                "missing_assertion_indices": missing,
                "task_id": task_id,
                "trial": trial,
                "message": f"judge 回显 {len(checks)} 条，任务定义 {len(assertions)} 条",
                "retryable": None,
                "at": _now(),
            }
        )
    return records, errors


def _termination_value(run: Any) -> str:
    """`TerminationReason` 的字符串值（pydantic str-enum 用 `.value`）。"""
    reason = getattr(run, "termination_reason", None)
    value = getattr(reason, "value", reason)
    text = str(value)
    return text.split(".")[-1].strip().lower()


def reward_record(
    run: Any,
    *,
    task: Any,
    task_id: str,
    trial: int,
    pricing: dict,
    messages: list[dict],
) -> dict | None:
    info = getattr(run, "reward_info", None)
    if info is None:
        return None
    termination = _termination_value(run)
    evaluated = termination in ("agent_stop", "user_stop")
    assertions = list(getattr(task.evaluation_criteria, "nl_assertions", None) or [])
    agent_cost = sum(m["cost_usd"] for m in messages if m["actor"] == "agent" and m["cost_usd"] is not None)
    user_cost = sum(
        m["cost_usd"] for m in messages if m["actor"] == "user_simulator" and m["cost_usd"] is not None
    )
    agent_measurable = any(m["actor"] == "agent" and m["cost_usd"] is not None for m in messages)
    user_measurable = any(
        m["actor"] == "user_simulator" and m["cost_usd"] is not None for m in messages
    )
    return {
        "record_kind": "reward",
        "task_id": task_id,
        "trial": trial,
        "evaluated": evaluated,
        "reward": float(info.reward),
        "reward_basis": [str(b) for b in (info.reward_basis or [])] or None,
        "reward_breakdown": _dump(getattr(info, "reward_breakdown", None)),
        "db_check": _dump(info.db_check),
        "action_checks": [_dump(a) for a in info.action_checks or []] or None,
        "communicate_checks": [_dump(c) for c in info.communicate_checks or []] or None,
        "env_assertions": [_dump(a) for a in info.env_assertions or []] or None,
        "nl_assertion_count": len(assertions),
        "termination_reason": termination,
        "duration_seconds": float(run.duration),
        "agent_cost_usd": agent_cost if agent_measurable else None,
        "user_cost_usd": user_cost if user_measurable else None,
        "upstream_agent_cost_usd": getattr(run, "agent_cost", None),
        "upstream_user_cost_usd": getattr(run, "user_cost", None),
        "agent_usage": _dump(getattr(run, "agent_usage", None)),
        "seed": getattr(run, "seed", None),
    }


def _dump(obj: Any) -> Any:
    if obj is None:
        return None
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if isinstance(obj, (list, tuple)):
        return [_dump(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _dump(v) for k, v in obj.items()}
    return obj


def db_snapshot_record(*, task_id: str, trial: int, environment: Any) -> dict:
    db = environment.tools.db.model_dump()
    canonical = _db_canon(db)
    return {
        "record_kind": "db_snapshot",
        "task_id": task_id,
        "trial": trial,
        "phase": "final",
        "db_sha256": sha256_canonical(canonical),
        "db": canonical,
        "db_normalization": "db-canon-v1",
        "upstream_db_hash": environment.get_db_hash() if hasattr(environment, "get_db_hash") else None,
    }


def _db_canon(db: Any) -> Any:
    """`db-canon-v1`：键排序、浮点 round 6、对象列表按 canonical 字符串排序。"""
    if isinstance(db, dict):
        return {str(k): _db_canon(db[k]) for k in sorted(db, key=str)}
    if isinstance(db, list):
        items = [_db_canon(item) for item in db]
        if all(isinstance(item, dict) for item in items):
            return sorted(items, key=canonical_json)
        return items
    if isinstance(db, float):
        return round(db, 6)
    return db


# --------------------------------------------------------------------------- #
# 组装
# --------------------------------------------------------------------------- #


def make_run_meta(
    *,
    frozen_block: dict,
    run_id: str,
    task_ids: list[str],
    seed: int | None,
) -> dict:
    return {
        "record_kind": "run_meta",
        "schema_version": SCHEMA_VERSION,
        "hash_spec": HASH_SPEC,
        "run_id": run_id,
        "exp_id": frozen_block["exp_id"],
        "group": frozen_block["group"],
        "mode": frozen_block["mode"],
        "data_source": "synthetic_fixture" if frozen_block["mode"] == "dry-run" else "upstream",
        "created_at": frozen_block["created_at"],
        "upstream_commit": frozen_block["upstream"]["commit"],
        "upstream_version": frozen_block["upstream"]["version"],
        "task_split": frozen_block["tasks"]["split"],
        "task_ids": task_ids,
        "seed": seed,
        "num_trials": frozen_block["num_trials"],
        "max_steps": frozen_block["max_steps"],
        "max_errors": frozen_block.get("max_errors"),
        "agent_features": frozen_block.get("agent_features"),
        "trace_sha256": "",
        "frozen_sha256": compute_frozen_sha256(frozen_block),
    }


def make_run_end(
    *,
    records: list[dict],
    pricing: dict,
    cost_by_role: dict,
    tokens_by_role: dict,
    aborted: bool = False,
    abort_reason: str | None = None,
) -> dict:
    rewards = [r for r in records if r["record_kind"] == "reward"]
    infra = [
        r for r in records if r["record_kind"] == "error" and r["kind"] == "infrastructure_error"
    ]
    errors = [r for r in records if r["record_kind"] == "error"]
    # 两次非法 JSON 的 judge cell 是独立类别：不算 infra（M1-10 验收口径是
    # 0 infra），但 V11 要求每个 cell 必须被某一类覆盖，故单列 judge_error。
    judge_errors = [r for r in errors if r["kind"] == "judge_error"]
    judge_calls = [r for r in records if r["record_kind"] == "judge_call"]
    totals = [cost_by_role.get(r) for r in ("agent", "user_simulator", "judge")]
    return {
        "record_kind": "run_end",
        "finished_at": _now(),
        "n_simulations": len(rewards) + len(infra) + len(judge_errors),
        "n_scored": len(rewards),
        "n_not_evaluated": sum(1 for r in rewards if not r["evaluated"]) + len(judge_errors),
        "n_infra_error": len(infra),
        "n_errors": len(errors),
        "n_judge_errors": len(judge_errors),
        "n_judge_retries": sum(1 for r in judge_calls if r.get("judge_retry")),
        "n_judge_calls": len(judge_calls),
        "aborted": aborted,
        "abort_reason": abort_reason,
        "tokens_by_role": tokens_by_role,
        "cost_by_role_usd": cost_by_role,
        "cost_total_usd": sum(totals) if all(v is not None for v in totals) else None,
        "price_table_version": pricing["version"],
    }


def stamp_run_id(records: list[dict], run_id: str) -> list[dict]:
    """给 `run_meta` 之外的每条记录补公共字段 `run_id`（§5.4）。"""
    for record in records[1:]:
        record["run_id"] = run_id
    return records


def seal_trace(records: list[dict]) -> list[dict]:
    """回填 run 级 `trace_sha256`（§5.3）：写入 `run_meta`，hash 输入剔除自身。"""
    records[0]["trace_sha256"] = compute_trace_sha256(records)
    return records


def write_trace(path: Path, records: list[dict]) -> None:
    lines = [json.dumps(record, ensure_ascii=False) for record in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #


# 8787 网关同时提供 Anthropic Messages 与 OpenAI Chat Completions 路由（M1-6 A1）：
# - 两条路由的 base 语义不同：LiteLLM 的 openai 路由拼 `/chat/completions`（base 必须以 /v1 结尾），
#   anthropic 路由拼 `/v1/messages`（base 不能带 /v1）。同一个 run 可能 GLM-5 作 user、K3 作 agent，
#   因此 base 必须**按角色分别规整**，不能共用一个字符串（Reviewer MAJOR-1）。
# - openai/* 还要显式 allow `reasoning_effort`，否则 LiteLLM 会抛
#   `UnsupportedParamsError: openai does not support parameters: ['reasoning_effort']`。
# 禁用 drop_params：它会把 effort 静默删掉，等于没传（TASKS M1-6 验收 ⑥）。
GATEWAY_OPENAI_ALLOWED_PARAMS = ("reasoning_effort",)
GATEWAY_KEY_ENV = "KARE_GATEWAY_KEY"
_OPENAI_BASE_SUFFIX = "/v1"
# 事故复盘（Reviewer MAJOR-2）：占位符 `[secret:...]` 曾被当真 key 发出去导致 401。
_PLACEHOLDER_KEY_RE = re.compile(r"^\[secret:.*\]$")


def _uses_openai_gateway(*models: str) -> bool:
    return any(model.startswith("openai/") for model in models)


def _gateway_api_base(model: str, api_base: str | None) -> str | None:
    """按 provider 规整 base：openai 补 `/v1`，anthropic 去 `/v1`，其它 provider 不用网关。"""
    if not api_base or not model.startswith(("anthropic/", "openai/")):
        return None
    base = api_base.strip().rstrip("/")
    if model.startswith("openai/"):
        return base if base.endswith(_OPENAI_BASE_SUFFIX) else base + _OPENAI_BASE_SUFFIX
    if base.endswith(_OPENAI_BASE_SUFFIX):
        return base[: -len(_OPENAI_BASE_SUFFIX)]
    return base


def _gateway_args(
    model: str, api_base: str | None, *, max_tokens: int | None = None
) -> dict:
    """单个角色的网关参数：规整后的 `api_base`；openai/* 另加 `allowed_openai_params`。

    `max_tokens` 显式写入 llm_args（M1-6 复审 MAJOR-2：frozen 的 max_tokens 不能是
    「不知道」的 null）；不传则保持上游/提供商默认，由 frozen 记 `max_tokens_source`。
    """
    base = _gateway_api_base(model, api_base)
    if base is None:
        return {}
    args: dict = {"api_base": base}
    if model.startswith("openai/"):
        args["allowed_openai_params"] = list(GATEWAY_OPENAI_ALLOWED_PARAMS)
    if max_tokens is not None:
        args["max_tokens"] = max_tokens
    return args


def _ensure_openai_route_key(
    llm_agent: str, llm_user: str, api_base: str | None
) -> str | None:
    """openai/* 网关路由：只认 `KARE_GATEWAY_KEY`，导出为 `OPENAI_API_KEY`，fail-closed。

    - **不把 `api_key` 放进 llm_args**：上游 `llm_utils.py` 会把 kwargs 写进 LLM 日志，
      密钥会落盘。这里只导出环境变量，LiteLLM 自己读；返回值只记变量名，不回显值。
    - **不回退 stale `OPENAI_API_KEY`**，也不接受未展开的 `[secret:...]` 占位符：
      这两个都会复现 8787 的 401 事故（Reviewer MAJOR-2），缺失即拒绝运行。
    - **必须有 `--api-base`**：空 base 时 LiteLLM 会静默回退到公网 `api.openai.com`，
      并把网关口令当 Bearer 发出去（Reviewer MAJOR-3）；这里直接 fail-closed，
      不依赖下游报错（M1-6 验收 ③「无静默 fallback」）。
    """
    if not _uses_openai_gateway(llm_agent, llm_user):
        return None
    if not (api_base or "").strip():
        raise SystemExit(
            "openai/* 网关路由必须给 --api-base；拒绝静默回退到公网 api.openai.com"
        )
    value = (os.environ.get(GATEWAY_KEY_ENV) or "").strip()
    if not value:
        raise SystemExit(
            f"openai/* 网关路由需要 {GATEWAY_KEY_ENV}；"
            "不回退 OPENAI_API_KEY/RETAIL_LAB_JUDGE_API_KEY"
        )
    if _PLACEHOLDER_KEY_RE.fullmatch(value):
        raise SystemExit(f"{GATEWAY_KEY_ENV} 是未展开的占位符 [secret:...]，拒绝发出请求")
    os.environ["OPENAI_API_KEY"] = value
    return f"env:{GATEWAY_KEY_ENV}"


# M1-6 复审 MAJOR-1/2 证据链：网关在每次模型响应里回 `x-kare-*` 头（Kare A1 路由），
# 其中 `x-kare-wire-sha256` 是网关实际发往 Bedrock 的请求体摘要。把它随每次模型调用
# 落进 trace，才能证明「run_trace 链路」而不是「直连 HTTP 探针」跑了同一个 wire。
GATEWAY_HEADER_KEYS = (
    "x-kare-model",
    "x-kare-reasoning-effort",
    "x-kare-wire-sha256",
    "x-kare-stripped-params",
)


def _gateway_headers(reply: Any) -> dict | None:
    """从 LiteLLM 响应对象取网关回显头；没有头就返回 None（不臆造）。

    Anthropic Messages 路由下 LiteLLM 把响应头改名为 `llm_provider-<name>`
    （litellm/llms/anthropic/common_utils.py:661-666），OpenAI 兼容路由保留原名；
    两种都要认，否则 user/judge 的 wire 证据会丢。
    """
    headers = getattr(reply, "_response_headers", None) or {}
    picked: dict[str, str] = {}
    for key in GATEWAY_HEADER_KEYS:
        value = headers.get(key)
        if value is None:
            value = headers.get(f"llm_provider-{key}")
        if value is not None:
            picked[key] = str(value)
    return picked or None


class _GatewayHeaderCapture:
    """按调用顺序收集网关回显头（单进程串行，无并发）。

    Reviewer m01205：上游 `tau2/utils/llm_utils.py:15` 是
    `from litellm import completion`，`:715` 调的是模块级旧绑定；只替换
    `litellm.completion` 属性挂不到真实上游调用。这里同时替换
    `litellm.completion` 与 `tau2.utils.llm_utils.completion`（judge 走
    上游 `generate` 也会经过后者），uninstall 时逐个恢复。
    """

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.last_gateway: dict | None = None
        self._original_completion: Any = None
        self._original_upstream: Any = None
        self._original_transform: Any = None

    def install(self) -> None:
        if self._original_completion is not None:
            return
        import litellm
        from tau2.utils import llm_utils

        original = litellm.completion
        original_upstream = llm_utils.completion

        def wrapped(*args: Any, **kwargs: Any) -> Any:
            reply = original(*args, **kwargs)
            gateway = _gateway_headers(reply)
            self.last_gateway = gateway
            usage, usage_raw = _usage_from_response(reply)
            self.calls.append(
                {
                    "model": kwargs.get("model"),
                    "gateway": gateway,
                    "usage": usage,
                    "usage_raw": usage_raw,
                }
            )
            return reply

        litellm.completion = wrapped  # type: ignore[assignment]
        llm_utils.completion = wrapped  # type: ignore[assignment]
        self._original_completion = original
        self._original_upstream = original_upstream

        # Reviewer MAJOR（m01569）：LiteLLM Anthropic 非流式分支只把响应头放进
        # `_hidden_params["additional_headers"]`（还改名为 llm_provider-*），从不写
        # `_response_headers`，所以 `/v1/messages`（user_simulator/judge）永远取不到
        # wire 证据。在 transform_response 返回处把 raw headers 原样补回。
        from litellm.llms.anthropic.chat.transformation import AnthropicConfig

        original_transform = AnthropicConfig.transform_response

        def wrapped_transform(
            inner_self: Any,
            model: str,
            raw_response: Any,
            model_response: Any,
            *args: Any,
            **kwargs: Any,
        ) -> Any:
            reply = original_transform(
                inner_self, model, raw_response, model_response, *args, **kwargs
            )
            _merge_gateway_headers(reply, getattr(raw_response, "headers", None))
            return reply

        AnthropicConfig.transform_response = wrapped_transform  # type: ignore[assignment]
        self._original_transform = original_transform

    def drain(self) -> list[dict]:
        calls, self.calls = self.calls, []
        return calls

    def uninstall(self) -> None:
        if self._original_completion is None:
            return
        import litellm
        from tau2.utils import llm_utils

        litellm.completion = self._original_completion  # type: ignore[assignment]
        llm_utils.completion = self._original_upstream  # type: ignore[assignment]
        if self._original_transform is not None:
            from litellm.llms.anthropic.chat.transformation import AnthropicConfig

            AnthropicConfig.transform_response = self._original_transform  # type: ignore[assignment]
            self._original_transform = None
        self._original_completion = None
        self._original_upstream = None
        self.last_gateway = None


def _merge_gateway_headers(reply: Any, headers: Any) -> None:
    """把 raw 响应头里的网关 allowlist 合并进 `_response_headers`。

    Reviewer MINOR（m016/03）：只在 `_response_headers` 全空时写会漏掉
    「LiteLLM 已先填了限流/追踪头」的情况；这里按 allowlist 合并，保留其他头。
    """
    if not headers:
        return
    incoming = {
        key.lower(): value
        for key, value in dict(headers).items()
        if key.lower() in GATEWAY_HEADER_KEYS
    }
    if not incoming:
        return
    merged = dict(getattr(reply, "_response_headers", None) or {})
    merged.update(incoming)
    reply._response_headers = merged


def _gateway_region(api_base: str | None) -> dict | None:
    """零成本读网关 `/health` 的 region（M1-6 复审 MAJOR-2：frozen 的 region 不能是 null）。

    失败一律返回 None，不阻塞实验；frozen 里 `region` 为 null 时同时写
    `region_source`，让核对者知道是「没采到」而不是「没记」。
    """
    if not (api_base or "").strip():
        return None
    base = api_base.strip().rstrip("/")
    if base.endswith(_OPENAI_BASE_SUFFIX):
        base = base[: -len(_OPENAI_BASE_SUFFIX)]
    url = f"{base}/health"
    try:
        import urllib.request

        with urllib.request.urlopen(url, timeout=2) as response:  # noqa: S310 - 本地网关
            payload = json.loads(response.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 - 证据采集失败不阻塞 run
        return None
    return {
        "region": payload.get("region"),
        "reported_model": payload.get("model"),
        "source": url,
    }


def spent_cny(costs_by_role: dict, fx_cny_per_usd: float) -> float:
    """已发生成本折 CNY；任一分角色成本为 `None` 的项按 0 累加（缺失不臆造）。"""
    total_usd = sum(v for v in costs_by_role.values() if v is not None)
    return total_usd * fx_cny_per_usd


def _agent_llm_args(
    llm_agent: str,
    api_base: str | None,
    *,
    temperature: float | None = None,
    reasoning_effort: str | None = None,
    max_tokens: int | None = None,
) -> dict:
    """agent 侧 LLM 参数：网关参数 + 显式采样覆盖（M1-0 ②，`None` = 不覆盖）。

    上游 `LLMAgent` 把 `llm_args` 原样透传给 `generate()`（`llm_agent.py:143`），
    `reasoning_effort` 由 `utils/llm_utils.py:535` 处理；因此这里是**唯一**注入点，
    不另建一套参数体系。`api_base` 按 agent 自己的 provider 规整（per-role base）。
    """
    args = _gateway_args(llm_agent, api_base, max_tokens=max_tokens)
    if temperature is not None:
        args["temperature"] = temperature
    if reasoning_effort is not None:
        args["reasoning_effort"] = reasoning_effort
    return args


def _load_tasks(task_ids: list[str]) -> list[Any]:
    from tau2.domains.retail.environment import get_tasks

    tasks = {str(task.id): task for task in get_tasks()}
    missing = [task_id for task_id in task_ids if task_id not in tasks]
    if missing:
        raise SystemExit(f"任务不存在：{missing}")
    return [tasks[task_id] for task_id in task_ids]


SPLITS_DIR = REPO_ROOT / "data" / "splits" / "retail50"


def _check_subset(task_ids: list[str], subset: str, *, allow_partial: bool) -> None:
    """`task_ids ⊆ subset`；Test 必须整 50 条，除非显式 `--allow-partial`（DESIGN §5.11）。

    两处 subset 目录：
    - 上游 `data/tau2/task_subsets/<name>.json`（Test=retail_50，sha 由 benchmark manifest 冻结）；
    - 本仓库冻结划分 `data/splits/retail50/<name>.json`（test/dev/regression/holdout/smoke，M0-6）。
    """
    project_path = SPLITS_DIR / f"{subset}.json"
    if not (UPSTREAM_DIR / "data" / "tau2" / "task_subsets" / f"{subset}.json").exists() and project_path.exists():
        payload = json.loads(project_path.read_text(encoding="utf-8"))
        if payload.get("status") != "FROZEN":
            print(f"{project_path} 未 FROZEN（status={payload.get('status')!r}），不允许跑实验", file=sys.stderr)
            raise SystemExit(2)
        subset_ids = payload["task_ids"]
        extra = [task_id for task_id in task_ids if task_id not in set(subset_ids)]
        if extra:
            print(f"task_ids 不在冻结划分 {subset}：{extra}", file=sys.stderr)
            raise SystemExit(2)
        if len(task_ids) != len(set(task_ids)):
            print(f"task_ids 有重复：{task_ids}", file=sys.stderr)
            raise SystemExit(2)
        if not allow_partial and len(task_ids) != len(subset_ids):
            print(
                f"划分 {subset} 有 {len(subset_ids)} 条，只给了 {len(task_ids)} 条；"
                "小规模标定请加 --allow-partial",
                file=sys.stderr,
            )
            raise SystemExit(2)
        return

    path = UPSTREAM_DIR / "data" / "tau2" / "task_subsets" / f"{subset}.json"
    if not path.exists():
        print(f"subset 不存在：{path}（本仓库划分目录 {SPLITS_DIR} 也没有 {subset}.json）", file=sys.stderr)
        raise SystemExit(2)
    payload = path.read_bytes()
    import hashlib

    digest = hashlib.sha256(payload).hexdigest()
    manifest_path = UPSTREAM_DIR / "data" / "tau2" / "benchmarks" / "text.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = subset.split("_")[0]
    entry = (manifest.get("task_subsets") or {}).get(expected) or {}
    if entry.get("sha256") and entry["sha256"] != digest:
        print(
            f"{subset} 内容已变（sha256 {digest} ≠ 冻结 {entry['sha256']}），"
            "按上游约定需发布新的 subset 名",
            file=sys.stderr,
        )
        raise SystemExit(2)
    subset_ids = json.loads(payload)["task_ids"]
    ids = set(subset_ids)
    extra = [task_id for task_id in task_ids if task_id not in ids]
    if extra:
        print(f"task_ids 不在 {subset}：{extra}（DESIGN §5.11 只允许冻结 frame 内任务）", file=sys.stderr)
        raise SystemExit(2)
    if not allow_partial and len(task_ids) != len(subset_ids):
        print(
            f"{subset} 有 {len(subset_ids)} 条，只给了 {len(task_ids)} 条；"
            "整份 Test 必须全跑，小规模标定请加 --allow-partial",
            file=sys.stderr,
        )
        raise SystemExit(2)
    dup = len(task_ids) != len(set(task_ids))
    if dup:
        print(f"task_ids 有重复：{task_ids}", file=sys.stderr)
        raise SystemExit(2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="生成 trace.jsonl + frozen.json（M0-4 ④）")
    parser.add_argument("--exp-id", required=True)
    parser.add_argument("--group", default="dry-run")
    parser.add_argument("--mode", default="experiment", choices=["experiment", "dry-run"])
    parser.add_argument("--task-ids", nargs="+", required=True)
    parser.add_argument("--num-trials", type=int, default=1)
    parser.add_argument(
        "--max-steps",
        type=int,
        default=200,  # V2 §8.2 锁定 200（上游 config.py:4 默认），改动须单独记录
    )
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--agent", default="llm_agent")
    parser.add_argument("--llm-agent", default="anthropic/zai.glm-5")
    parser.add_argument("--llm-user", default="anthropic/zai.glm-5")
    parser.add_argument(
        "--agent-temperature",
        type=float,
        default=None,
        help="agent 采样温度覆盖（不传=沿用上游默认 0.0；显式传入会改变 is_upstream_default）",
    )
    parser.add_argument(
        "--agent-reasoning-effort",
        default=None,
        choices=["none", "minimal", "low", "medium", "high", "xhigh", "max"],
        help="agent reasoning effort（透传上游 llm_utils；不传=不注入该参数）",
    )
    parser.add_argument(
        "--agent-max-tokens",
        type=int,
        default=None,
        help="agent 每次调用的 max_tokens（显式写入 llm_args 与 frozen；不传=提供商默认）",
    )
    parser.add_argument(
        "--user-max-tokens",
        type=int,
        default=None,
        help="user simulator 每次调用的 max_tokens（显式写入 llm_args 与 frozen；不传=提供商默认）",
    )
    parser.add_argument(
        "--judge-max-tokens",
        type=int,
        default=None,
        help="judge 判分调用的 max_tokens（写入 judge args 与 frozen；不传=上游默认）",
    )
    parser.add_argument(
        "--api-base",
        default=os.environ.get("RETAIL_LAB_LLM_BASE_URL", judge_mod.JUDGE_BASE_URL_DEFAULT),
        help="agent / user simulator 走的网关 base URL（judge 用同一网关）",
    )
    parser.add_argument("--max-errors", type=int, default=10)
    parser.add_argument(
        "--budget-cap-cny",
        type=float,
        default=None,
        help="用户批准的本次 run 花费上限（CNY）；不传则 frozen 记 null，脚本不替用户设限",
    )
    parser.add_argument("--budget-approved-by", default="user")
    parser.add_argument(
        "--budget-approved-at",
        default=None,
        help="用户批准本次预算的时间（ISO8601）；不传则冻结时如实记 null",
    )
    parser.add_argument(
        "--budget-scope",
        default=None,
        help="预算覆盖范围说明；不传则按 group/exp_id 推导，不写死 M0 口径",
    )
    parser.add_argument(
        "--batch-plan",
        type=Path,
        default=None,
        help=(
            "批次预算计划（YAML/JSON）：{batch_id, total_cap_usd, groups:{组名: cap_usd}}。"
            "启动前校验各组 cap 之和 <= total_cap_usd，超了 exit 2；运行中按台账累计"
            "花费，超总 cap 优雅停。不传=不做聚合闸门（单组 --budget-cap-cny 仍生效）"
        ),
    )
    parser.add_argument("--subset", default=DEFAULT_SUBSET)
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help=f"允许 task_ids 少于 {DEFAULT_SUBSET} 全量（成本标定/冒烟用，不得当 Test 结果报）",
    )
    parser.add_argument(
        "--enhanced-group",
        default="B0",
        choices=available_feature_groups(),
        help="enhanced Agent 的消融组（仅 --agent enhanced 生效；默认 B0=模块全关）",
    )
    parser.add_argument("--output", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.mode == "experiment" and args.group == "dry-run":
        raise SystemExit("mode=experiment 时 --group 不能是 dry-run")
    if args.mode == "dry-run":
        raise SystemExit(
            "dry-run 不落 trace：本脚本只产出真实 run 的 trace；"
            "零成本编排验证用 tests/fixtures/dry_run/ 的固件"
        )

    ensure_locked()
    _check_subset(args.task_ids, args.subset, allow_partial=args.allow_partial)

    # TASKS §4.2 #8：trace 入口也必须注册自定义 Agent，否则 `--agent enhanced`
    # 在 build orchestrator 时才报 factory not found。注册必须早于任何构建。
    registered = register_all()
    if registered:
        print(f"注册自定义 Agent：{', '.join(registered)}", file=sys.stderr)

    agent_features: dict | None = None
    if args.agent == ENHANCED_AGENT_NAME:
        try:
            feature_config = load_feature_config(args.enhanced_group)
            observed = validate_feature_config(feature_config)
        except ValueError as exc:
            print(f"enhanced 配置校验失败：{exc}", file=sys.stderr)
            raise SystemExit(2) from exc
        agent_features = feature_config.to_frozen()
        os.environ["RETAIL_LAB_FEATURES"] = json.dumps(
            agent_features, ensure_ascii=False, sort_keys=True
        )
        print(
            "enhanced 模块："
            f"group={agent_features['group']} "
            f"enabled={','.join(agent_features['enabled_modules']) or '(none)'} "
            f"config_sha256={agent_features['config_sha256'][:12]} "
            f"bad_cases(dev/reg)={len(observed['dev'])}/{len(observed['regression'])}",
            file=sys.stderr,
        )

    pricing = load_pricing()
    judge_args = dict(judge_mod.JUDGE_ARGS_DEFAULT)
    if args.judge_max_tokens is not None:
        judge_args["max_tokens"] = args.judge_max_tokens
    judge_mod.apply_judge_override(args=judge_args)
    judge_state = judge_mod.require_judge_override()
    # ADR-0015：先确认价目覆盖本次三角色实际模型，再创建任何 run 产物。
    enforce_pricing_coverage(
        pricing,
        {
            "agent": args.llm_agent,
            "user_simulator": args.llm_user,
            "judge": (judge_state or {}).get("model"),
        },
    )
    # 复核 51-2：多组同批跑时只有单组 cap，没有跨组聚合闸门。--batch-plan 在创建
    # 任何 run 产物之前校验「各组 cap 之和 <= 总 cap」，并读台账拿本批已花金额。
    batch_budget: dict | None = None
    batch_prior_usd = 0.0
    batch_ledger: Path | None = None
    if args.batch_plan is not None:
        run_group = args.enhanced_group if args.agent == ENHANCED_AGENT_NAME else args.group
        fx_now = load_fx()
        run_cap_usd = (
            round(args.budget_cap_cny / float(fx_now["fx_cny_per_usd"]), 2)
            if args.budget_cap_cny is not None
            else None
        )
        try:
            batch_plan = load_batch_plan(args.batch_plan)
            batch_budget = validate_batch_plan(
                batch_plan, group=run_group, run_cap_usd=run_cap_usd
            )
            batch_ledger = batch_ledger_path(args.batch_plan, batch_plan)
            ledger = load_batch_ledger(batch_ledger)
            if ledger.get("batch_id") not in (None, batch_plan.get("batch_id")):
                raise BatchBudgetError(
                    f"台账 batch_id={ledger.get('batch_id')!r} 与 plan="
                    f"{batch_plan.get('batch_id')!r} 不一致"
                )
            batch_prior_usd = prior_spent_usd(ledger)
            total_cap_usd = batch_budget["total_cap_usd"]
            if batch_prior_usd >= total_cap_usd:
                raise BatchBudgetError(
                    f"本批已花 ${batch_prior_usd:.4f} >= 总 cap ${total_cap_usd:.4f}，拒绝启动"
                )
            batch_budget["prior_spent_usd"] = batch_prior_usd
            batch_budget["remaining_total_cap_usd"] = round(total_cap_usd - batch_prior_usd, 6)
            batch_budget["ledger_path"] = str(batch_ledger)
        except BatchBudgetError as exc:
            print(f"[run_trace] 聚合预算闸门拒绝启动：{exc}", file=sys.stderr, flush=True)
            raise SystemExit(2) from exc
        print(
            f"[run_trace] 批次预算：batch={batch_budget.get('batch_id')} "
            f"总 cap=${batch_budget['total_cap_usd']:.4f} "
            f"各组 cap 之和=${batch_budget['sum_group_caps_usd']:.4f} "
            f"已花=${batch_prior_usd:.4f} 本次组={run_group} "
            f"本组 cap=${batch_budget['current_group_cap_usd']:.4f}",
            file=sys.stderr,
            flush=True,
        )
    out_dir = args.output or (REPO_ROOT / "experiments" / args.exp_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    trace_path = out_dir / "trace.jsonl"
    frozen_path = out_dir / "frozen.json"
    if trace_path.exists():
        raise SystemExit(f"{trace_path} 已存在，拒绝覆盖已有 run")

    key_source = _ensure_openai_route_key(args.llm_agent, args.llm_user, args.api_base)
    if key_source:
        print(f"openai 网关路由鉴权：{key_source}（密钥值不落日志）", file=sys.stderr)
    agent_api_base = _gateway_api_base(args.llm_agent, args.api_base)
    user_api_base = _gateway_api_base(args.llm_user, args.api_base)
    # M1-6 复审 MAJOR-2：region 从网关 /health 零成本采集，失败为 null 并留 source。
    gateway_region = _gateway_region(args.api_base)

    frozen = build_frozen(
        exp_id=args.exp_id,
        group=args.group,
        mode=args.mode,
        task_ids=args.task_ids,
        task_split=args.subset,
        task_set_path=UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json",
        seed=args.seed,
        num_trials=args.num_trials,
        max_steps=args.max_steps,
        max_errors=args.max_errors,
        pricing=pricing,
        agent_impl=args.agent,
        llm_agent=args.llm_agent,
        llm_user=args.llm_user,
        batch_budget=batch_budget,
        fx=load_fx(),
        cap_cny=args.budget_cap_cny,
        approved_by=args.budget_approved_by if args.budget_cap_cny is not None else None,
        approved_at=args.budget_approved_at,
        budget_scope=(
            args.budget_scope
            or f"{args.group} 组 {args.exp_id} 的花费上限"
        ),
        agent_temperature=args.agent_temperature,
        agent_reasoning_effort=args.agent_reasoning_effort,
        agent_api_base=agent_api_base,
        user_api_base=user_api_base,
        gateway_key_source=key_source,
        gateway_region=gateway_region,
        agent_max_tokens=args.agent_max_tokens,
        user_max_tokens=args.user_max_tokens,
        judge_max_tokens=args.judge_max_tokens,
        agent_features=agent_features,
    )
    write_frozen(frozen_path, frozen)

    from tau2.data_model.simulation import TextRunConfig
    from tau2.runner.build import build_text_orchestrator
    from tau2.runner.simulation import run_simulation

    tasks = _load_tasks(args.task_ids)
    # per-role base（Reviewer MAJOR-1）：user 走 anthropic 时 base 不带 /v1，
    # agent 走 openai 时 base 必须以 /v1 结尾；两者用同一个 --api-base 但分别规整。
    llm_args = _gateway_args(args.llm_user, args.api_base, max_tokens=args.user_max_tokens)
    llm_args_agent = _agent_llm_args(
        args.llm_agent,
        args.api_base,
        temperature=args.agent_temperature,
        reasoning_effort=args.agent_reasoning_effort,
        max_tokens=args.agent_max_tokens,
    )
    config = TextRunConfig(
        domain="retail",
        agent=args.agent,
        llm_agent=args.llm_agent,
        llm_user=args.llm_user,
        llm_args_agent=llm_args_agent,
        llm_args_user=dict(llm_args),
        max_steps=args.max_steps,
        max_errors=args.max_errors,
        seed=args.seed,
    )

    run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{args.exp_id}-{uuid.uuid4().hex[:8]}"
    records: list[dict] = [make_run_meta(frozen_block=frozen, run_id=run_id, task_ids=args.task_ids, seed=args.seed)]
    tokens_by_role: dict[str, dict | None] = {r: None for r in ("agent", "user_simulator", "judge")}
    costs_by_role: dict[str, float | None] = {r: None for r in ("agent", "user_simulator", "judge")}
    judge_call_seq = 0
    fx_cny_per_usd = float(load_fx()["fx_cny_per_usd"])
    budget_hit = False
    budget_hit_kind: str | None = None
    spent_at_stop: float | None = None
    aborted_reason: str | None = None
    n_judge_retries = 0
    n_judge_calls = 0
    partial_path = trace_path.with_name("trace.partial.jsonl")
    partial_fh = open(partial_path, "w", encoding="utf-8")  # noqa: SIM115
    previous_signals = _install_abort_signals()

    def check_budget(spent_cny_value: float) -> str | None:
        return budget_stop_reason(
            spent_cny_value=spent_cny_value,
            cap_cny=args.budget_cap_cny,
            batch_total_cap_usd=(batch_budget or {}).get("total_cap_usd"),
            batch_prior_usd=batch_prior_usd,
            fx_cny_per_usd=fx_cny_per_usd,
        )

    def budget_stop_text(reason: str, task_id: str, trial: int) -> str:
        if reason == "batch":
            total_usd = float((batch_budget or {})["total_cap_usd"])
            used = batch_prior_usd + (spent_at_stop or 0.0) / fx_cny_per_usd
            return (
                f"[run_trace] 批次累计预算超限：本批已花 ${used:.4f} > 总 cap "
                f"${total_usd:.4f}（task={task_id} trial={trial}，本次 ¥{spent_at_stop:.2f}），"
                f"停止后续任务"
            )
        return (
            f"[run_trace] 预算超限：已花费 ¥{spent_at_stop:.2f} > 上限 "
            f"¥{args.budget_cap_cny:.2f}（task={task_id} trial={trial}），停止后续任务"
        )

    # M1-6 复审 MAJOR-2：把每次模型调用的网关回显头（含 wire sha）挂到 trace 上。
    gateway_capture = _GatewayHeaderCapture()
    gateway_capture.install()
    judge_mod.set_gateway_lookup(lambda: gateway_capture.last_gateway)
    _append_partial(partial_fh, records[:1], run_id)
    try:
        for trial in range(args.num_trials):
            for task in tasks:
                task_id = str(task.id)
                cell_start = len(records)
                judge_mod.reset_calls()
                gateway_capture.drain()  # 清掉上一条 simulation 可能残留的调用
                try:
                    orchestrator = build_text_orchestrator(config, task, seed=args.seed + trial)
                    run = run_simulation(orchestrator)
                except json.JSONDecodeError as exc:
                    # Reviewer 复核 18 MINOR-2：只有「本 cell 最后一次 judge 调用
                    # 确实非法」才走 judge_error；其它 JSON 错误按普通异常中止。
                    calls = judge_mod.judge_calls()
                    if not calls or calls[-1].get("json_valid") is not False:
                        raise
                    # Reviewer ceb6941 ④：judge 两次非法 JSON 后，该 task 记
                    # not_evaluated（不写 reward、不计 scored），不得判 PASS。
                    gateway_calls = gateway_capture.drain()
                    if calls:
                        gateway_calls = gateway_calls[: -len(calls)]
                    cell_records: list[dict] = judge_call_records(
                        calls,
                        task_id=task_id,
                        trial=trial,
                        pricing=pricing,
                        start_index=judge_call_seq,
                    )
                    judge_call_seq += len(cell_records)
                    n_judge_calls += len(cell_records)
                    n_judge_retries += sum(1 for r in cell_records if r.get("judge_retry"))
                    cell_records.append(
                        {
                            "record_kind": "error",
                            "kind": "judge_error",
                            "termination_reason": "judge_json_invalid",
                            "missing_assertion_indices": None,
                            "task_id": task_id,
                            "trial": trial,
                            "message": f"judge JSON 解析失败（重试一次后仍失败）：{exc}",
                            "retryable": None,
                            "at": _now(),
                        }
                    )
                    # Reviewer 复核 18 MINOR-1：run 对象已丢，但该 cell 已发生的
                    # agent/user 调用仍要计入 tokens/cost 与预算（否则低估花费）。
                    failed_messages = []
                    for call in gateway_calls:
                        role = _role_of_model(
                            call.get("model"),
                            agent_model=args.llm_agent,
                            user_model=args.llm_user,
                        )
                        if role is None:
                            continue
                        usage = call.get("usage") or {}
                        cost = message_cost(
                            pricing,
                            role,
                            usage.get("input_tokens"),
                            usage.get("output_tokens"),
                            usage.get("cached_input_tokens"),
                            usage.get("cache_write_input_tokens"),
                        )
                        failed_messages.append(
                            {"actor": role, "usage": usage, "cost_usd": cost}
                        )
                    records.extend(cell_records)
                    _append_partial(partial_fh, records[cell_start:], run_id)
                    _accumulate(tokens_by_role, costs_by_role, failed_messages, cell_records)
                    print(
                        f"[run_trace] judge JSON 两次非法，task={task_id} trial={trial} 记 not_evaluated",
                        file=sys.stderr,
                        flush=True,
                    )
                    spent_at_stop = spent_cny(costs_by_role, fx_cny_per_usd)
                    reason = check_budget(spent_at_stop)
                    if reason is not None:
                        budget_hit = True
                        budget_hit_kind = reason
                        print(
                            budget_stop_text(reason, task_id, trial),
                            file=sys.stderr,
                            flush=True,
                        )
                        break
                    continue

                # judge 调用发生在 run_simulation 内的评估阶段，顺序在会话之后；
                # 它们已由 judge._record_call 单独记 gateway，这里从 message 池里剔掉，
                # 避免与同模型（GLM-5）的 user 消息错配。
                calls = judge_mod.judge_calls()
                gateway_calls = gateway_capture.drain()
                if calls:
                    gateway_calls = gateway_calls[: -len(calls)]
                call_records = judge_call_records(
                    calls, task_id=task_id, trial=trial, pricing=pricing, start_index=judge_call_seq
                )
                judge_call_seq += len(call_records)
                n_judge_calls += len(call_records)
                n_judge_retries += sum(1 for r in call_records if r.get("judge_retry"))
                last_call = call_records[-1] if call_records else None

                messages = message_records(
                    run,
                    task_id=task_id,
                    trial=trial,
                    pricing=pricing,
                    gateway_calls=gateway_calls,
                    agent_model=args.llm_agent,
                    user_model=args.llm_user,
                )
                assertions, assertion_errors = assertion_records(
                    run,
                    task=task,
                    task_id=task_id,
                    trial=trial,
                    call_id=last_call["call_id"] if last_call else None,
                    prompt_sha256=last_call["prompt_sha256"] if last_call else None,
                )
                if last_call:
                    for record in assertions:
                        record["call_id"] = last_call["call_id"]
                reward = reward_record(
                    run, task=task, task_id=task_id, trial=trial, pricing=pricing, messages=messages
                )

                records.extend(messages)
                records.extend(call_records)
                records.extend(assertions)
                records.extend(assertion_errors)
                if reward is not None:
                    records.append(reward)
                    records.append(
                        db_snapshot_record(
                            task_id=task_id, trial=trial, environment=orchestrator.environment
                        )
                    )
                else:
                    termination = _termination_value(run)
                    records.append(
                        {
                            "record_kind": "error",
                            "kind": "infrastructure_error"
                            if "infrastructure" in termination.lower()
                            else "simulation_error",
                            "termination_reason": termination,
                            "missing_assertion_indices": None,
                            "task_id": task_id,
                            "trial": trial,
                            "message": f"上游未给 RewardInfo（termination_reason={termination}）",
                            "retryable": None,
                            "at": _now(),
                        }
                    )

                _accumulate(tokens_by_role, costs_by_role, messages, call_records)
                # 每条 simulation 结束即追加落盘，异常/被终止也不丢已完成 cell。
                _append_partial(partial_fh, records[cell_start:], run_id)

                # M1-2 ④：硬上限在执行中生效（此前只写进 frozen、并不拦）。
                # 每完成一条 simulation 结算一次；超限即不再开始下一条，最坏超支
                # 上界是「单条 simulation 的成本」，而不是整批。
                spent_at_stop = spent_cny(costs_by_role, fx_cny_per_usd)
                reason = check_budget(spent_at_stop)
                if reason is not None:
                    budget_hit = True
                    budget_hit_kind = reason
                    print(
                        budget_stop_text(reason, task_id, trial),
                        file=sys.stderr,
                        flush=True,
                    )
                    break
            if budget_hit:
                break
    except KeyboardInterrupt as exc:
        aborted_reason = f"收到中止信号：{exc}"
    except BaseException as exc:  # noqa: BLE001 - 保留已有 cell 后继续抛
        aborted_reason = f"{type(exc).__name__}: {exc}"
    finally:
        _restore_abort_signals(previous_signals)
        judge_mod.set_gateway_lookup(None)
        gateway_capture.uninstall()
        partial_fh.close()
        run_end = make_run_end(
            records=records,
            pricing=pricing,
            cost_by_role=costs_by_role,
            tokens_by_role=tokens_by_role,
            aborted=aborted_reason is not None,
            abort_reason=aborted_reason,
        )
        records.append(run_end)
        stamp_run_id(records, run_id)
        seal_trace(records)
        write_trace(trace_path, records)
        finish_frozen(
            frozen_path,
            trace_sha256=records[0]["trace_sha256"],
            n_records=len(records),
            counters={
                "n_scored": run_end["n_scored"],
                "n_not_evaluated": run_end["n_not_evaluated"],
                "n_infra_error": run_end["n_infra_error"],
                "n_errors": run_end["n_errors"],
                "n_judge_errors": run_end["n_judge_errors"],
                "n_judge_retries": run_end["n_judge_retries"],
                "aborted": run_end["aborted"],
            },
        )
        if batch_budget is not None and batch_ledger is not None:
            try:
                record_batch_run(
                    batch_ledger,
                    batch_id=batch_budget.get("batch_id"),
                    group=batch_budget.get("current_group") or "",
                    run_id=run_id,
                    spent_usd=spent_cny(costs_by_role, fx_cny_per_usd) / fx_cny_per_usd,
                    trace_sha256=records[0]["trace_sha256"],
                )
                print(f"[run_trace] 批次台账已更新：{batch_ledger}", flush=True)
            except (BatchBudgetError, OSError) as exc:
                # 台账写失败不能掩盖 run 本身的结果；显式告警，后续 run 会少算这笔。
                print(f"[run_trace] 批次台账写入失败：{exc}", file=sys.stderr, flush=True)
        partial_path.unlink(missing_ok=True)

    from retail_lab.trace import TraceValidationError, validate_trace

    print(f"[run_trace] wrote {trace_path} ({len(records)} records)", flush=True)
    retry_rate = (n_judge_retries / n_judge_calls) if n_judge_calls else 0.0
    print(
        f"[run_trace] judge 调用 {n_judge_calls}，重试 {n_judge_retries}，重试率 {retry_rate:.2%}",
        flush=True,
    )
    if retry_rate > 0.05:
        marker = out_dir / "RETRY_RATE_EXCEEDED.txt"
        marker.write_text(
            f"judge 重试率 {retry_rate:.2%} > 5%（{n_judge_retries}/{n_judge_calls}）\n"
            f"run_id={run_id}\ntrace_sha256={records[0]['trace_sha256']}\n",
            encoding="utf-8",
        )
        print(f"[run_trace] 重试率超过 5%，标记写在 {marker}；需停跑复审", file=sys.stderr, flush=True)
    if aborted_reason:
        # 中止 run 是证据而不是可评估结果：cell 不完整，按定义无法通过 V11
        # 的「每 cell 必有 reward/infra」检查，故不做严格校验，只落 ABORTED 标记。
        marker = out_dir / "ABORTED.txt"
        marker.write_text(
            f"run 中止：{aborted_reason}\n"
            f"n_scored={run_end['n_scored']} n_infra_error={run_end['n_infra_error']} "
            f"n_errors={run_end['n_errors']}\n"
            f"run_id={run_id}\ntrace_sha256={records[0]['trace_sha256']}\n",
            encoding="utf-8",
        )
        print(f"[run_trace] run 已中止，证据写到 {marker}（aborted run 不做严格校验）", file=sys.stderr, flush=True)
        return 4
    try:
        summary = validate_trace(trace_path, frozen_path)
    except TraceValidationError as exc:
        marker = out_dir / "VALIDATION_FAILED.txt"
        marker.write_text(
            f"{exc.render()}\ntrace={trace_path}\nfrozen={frozen_path}\n",
            encoding="utf-8",
        )
        print(f"[run_trace] 自校验失败，产物不可用：{exc.render()}", file=sys.stderr, flush=True)
        print(f"[run_trace] 原因写在 {marker}；修好后删除该目录再重跑", file=sys.stderr, flush=True)
        return 1
    print(
        f"[run_trace] validate_trace OK: {summary['n_records']} records, "
        f"run_id={summary['run_id']}, trace_sha256={summary['trace_sha256']}",
        flush=True,
    )
    if budget_hit:
        marker = out_dir / "BUDGET_EXCEEDED.txt"
        if budget_hit_kind == "batch" and batch_budget is not None:
            used_usd = batch_prior_usd + (spent_at_stop or 0.0) / fx_cny_per_usd
            reason = (
                f"批次累计已花 ${used_usd:.4f}，超过总 cap "
                f"${batch_budget['total_cap_usd']:.4f}"
                f"（batch={batch_budget.get('batch_id')}，本次 run ¥{spent_at_stop:.2f}，"
                f"本次 run 单组上限 "
                f"{'¥%.2f' % args.budget_cap_cny if args.budget_cap_cny is not None else '未设'}"
                f"）"
            )
        else:
            reason = f"已花费 ¥{spent_at_stop:.2f}，超过本次上限 ¥{args.budget_cap_cny:.2f}"
        marker.write_text(
            f"{reason}\n"
            f"run_id={summary['run_id']}\ntrace_sha256={summary['trace_sha256']}\n"
            f"n_records={summary['n_records']}\n",
            encoding="utf-8",
        )
        print(f"[run_trace] 因预算上限提前停止，标记写在 {marker}；trace 本身已通过校验", flush=True)
        return 3
    return 0

def _install_abort_signals() -> dict:
    """SIGTERM/SIGINT 转成 KeyboardInterrupt，让 finally 仍能落盘。"""
    import signal

    previous: dict = {}

    def _handler(signum, frame):  # noqa: ANN001
        raise KeyboardInterrupt(f"signal {signum}")

    for sig in (signal.SIGTERM, signal.SIGINT):
        previous[sig] = signal.getsignal(sig)
        signal.signal(sig, _handler)
    return previous


def _restore_abort_signals(previous: dict) -> None:
    import signal

    for sig, handler in previous.items():
        signal.signal(sig, handler)


def _append_partial(fh, new_records: list[dict], run_id: str) -> None:
    """每条 simulation 结束即追加到 trace.partial.jsonl（被 SIGKILL 也留底）。"""
    for record in new_records:
        record.setdefault("run_id", run_id)
        fh.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
    fh.flush()
    os.fsync(fh.fileno())


def _accumulate(
    tokens_by_role: dict, costs_by_role: dict, messages: list[dict], calls: list[dict]
) -> None:
    for role, actor in (("agent", "agent"), ("user_simulator", "user_simulator")):
        usage = [m["usage"] for m in messages if m["actor"] == actor and m["usage"]]
        if usage:
            agg = tokens_by_role[role] or {
                "input_tokens": 0,
                "output_tokens": 0,
                "cached_input_tokens": 0,
                "cache_write_input_tokens": 0,
            }
            for item in usage:
                for key in ("input_tokens", "output_tokens", "cached_input_tokens", "cache_write_input_tokens"):
                    if item.get(key) is not None:
                        agg[key] = (agg[key] or 0) + item[key]
            tokens_by_role[role] = agg
        costs = [m["cost_usd"] for m in messages if m["actor"] == actor and m["cost_usd"] is not None]
        if costs:
            costs_by_role[role] = (costs_by_role[role] or 0.0) + sum(costs)
    if calls:
        agg = tokens_by_role["judge"] or {
            "input_tokens": 0,
            "output_tokens": 0,
            "cached_input_tokens": 0,
            "cache_write_input_tokens": 0,
        }
        for call in calls:
            for key in ("input_tokens", "output_tokens", "cached_input_tokens", "cache_write_input_tokens"):
                if call.get(key) is not None:
                    agg[key] = (agg[key] or 0) + call[key]
        tokens_by_role["judge"] = agg
        costs = [c["cost_usd"] for c in calls if c["cost_usd"] is not None]
        if costs:
            costs_by_role["judge"] = (costs_by_role["judge"] or 0.0) + sum(costs)


if __name__ == "__main__":
    raise SystemExit(main())
