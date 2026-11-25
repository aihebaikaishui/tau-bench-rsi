#!/usr/bin/env python3
"""M1-3 三层复算（被测 run 只读，不重跑仿真）。

Tier① 确定性分量：从 trace 的 message 记录重建 tau2 Message，在全新 retail
env 上重放工具调用，比对 (a) 重放后的 get_db_hash / get_user_db_hash 与 trace
db_snapshot.upstream_db_hash；(b) 独立重建的 gold env 与 predicted 的匹配布尔
是否逐条等于 reward.db_check.db_match。差异必须为 0。

Tier② 缓存 verdict 复算：用 trace 里已落盘的 assertion_eval verdict 重建完整
官方 reward（reward_basis 各分量相乘），逐 (task,trial) 比对 reward.reward，
并复算 TSR / pass^3；本层禁网、stub 掉 judge，任何模型调用都算失败。

Tier③ judge 重评准备（默认 dry-run）：stub 掉 generate 抓取官方 prompt，校验
重建的 system prompt sha256 是否等于 trace judge_call.prompt_sha256，输出调用
次数与预算；真正重评需 `--execute-tier3` + 预算批准，本轮不执行。

用法：
  PYTHONPATH=src:upstream/tau2-bench/src .venv/bin/python \
      experiments/m1-3/replay_tiers.py \
      --trace experiments/m1-A-001/trace.jsonl \
      --frozen experiments/m1-A-001/frozen.json \
      --out experiments/m1-3/m1-A-001-replay.json \
      --tiers 1,2,3
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "upstream" / "tau2-bench" / "src"))

from loguru import logger  # noqa: E402

logger.remove()  # tau2 DEBUG 日志会刷屏，复算脚本不需要

from retail_lab.trace import (  # noqa: E402
    canonical_json,
    compute_trace_sha256,
    sha256_canonical,
    sha256_text,
    verdicts_sha256,
)


# --------------------------------------------------------------------------- #
# 通用
# --------------------------------------------------------------------------- #


def load_records(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def group(records: Iterable[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for rec in records:
        out[rec.get("record_kind", "")].append(rec)
    return out


def msg_key(rec: dict) -> tuple[str, int]:
    return str(rec["task_id"]), int(rec["trial"])


def _to_messages(records: list[dict]) -> list[Any]:
    """trace message 记录 → tau2 官方 Message 对象（只依赖 data_model）。"""
    from tau2.data_model.message import (
        AssistantMessage,
        ToolCall,
        ToolMessage,
        UserMessage,
    )

    messages = []
    for rec in records:
        role = rec["role"]
        common = dict(
            role=role,
            content=rec.get("content"),
            turn_idx=rec.get("turn_idx"),
            timestamp=rec.get("timestamp"),
        )
        if role == "assistant":
            tool_calls = [ToolCall(**tc) for tc in (rec.get("tool_calls") or [])]
            messages.append(AssistantMessage(**common, tool_calls=tool_calls))
        elif role == "user":
            messages.append(UserMessage(**common))
        elif role == "tool":
            messages.append(
                ToolMessage(
                    **common,
                    id=rec["tool_call_id"],
                    error=bool(rec.get("tool_error")),
                    execution_status=rec.get("execution_status"),
                )
            )
        else:  # system 不进 retail trace，出现了就明确报错
            raise ValueError(f"unexpected role: {role}")
    return messages


def _initial_state(task: Any):
    state = task.initial_state
    if state is None:
        return None, None, []
    return (
        state.initialization_data,
        state.initialization_actions,
        list(state.message_history or []),
    )


def _gold_env(task: Any):
    """官方 EnvironmentEvaluator 的 gold 环境：逐 action try/except 后继续。"""
    from tau2.domains.retail.environment import get_environment

    init_data, init_actions, init_msgs = _initial_state(task)
    env = get_environment()
    env.set_state(
        initialization_data=init_data,
        initialization_actions=init_actions,
        message_history=init_msgs,
        strict=True,
    )
    errors = []
    actions = (task.evaluation_criteria.actions if task.evaluation_criteria else None) or []
    for action in actions:
        try:
            env.make_tool_call(
                tool_name=action.name,
                requestor=action.requestor,
                **action.arguments,
            )
        except Exception as exc:  # noqa: BLE001 - 官方 evaluator_env.py:105-110 同样吞掉
            errors.append(
                {"action": getattr(action, "action_id", None), "error": type(exc).__name__, "detail": str(exc)[:200]}
            )
    return env, errors


def _db_canon(obj: Any) -> Any:
    """与 scripts/run_trace.py 的 db-canon-v1 同口径：键排序、浮点 round 6。"""
    if isinstance(obj, dict):
        return {str(k): _db_canon(obj[k]) for k in sorted(obj, key=str)}
    if isinstance(obj, list):
        items = [_db_canon(item) for item in obj]
        if all(isinstance(item, dict) for item in items):
            return sorted(items, key=canonical_json)
        return items
    if isinstance(obj, float):
        return round(obj, 6)
    return obj


def _digest(messages: list[Any], *, system_only: bool = False) -> str | None:
    """与 src/retail_lab/judge.py:_prompt_digest 同口径。"""
    parts = []
    for message in messages:
        role = getattr(message, "role", None)
        if system_only and role != "system":
            continue
        parts.append({"role": role, "content": getattr(message, "content", None)})
    if not parts:
        return None
    return sha256_canonical(parts)


# --------------------------------------------------------------------------- #
# Tier①
# --------------------------------------------------------------------------- #


def replay_db(trace_path: Path, strict_modes: list[bool]) -> dict:
    from tau2.domains.retail.environment import get_environment, get_tasks

    records = load_records(trace_path)
    grouped = group(records)
    messages = defaultdict(list)
    for rec in grouped["message"]:
        messages[msg_key(rec)].append(rec)

    snapshots = {msg_key(r): r for r in grouped["db_snapshot"]}
    rewards = {msg_key(r): r for r in grouped["reward"]}
    tasks = {str(t.id): t for t in get_tasks(None)}

    per_trial: list[dict] = []
    gold_errors: list[dict] = []
    tail = []
    for key in sorted(messages, key=lambda k: (int(k[0]), k[1])):
        task_id, trial = key
        task = tasks[task_id]
        gold, gerrs = _gold_env(task)
        gold_db, gold_user = gold.get_db_hash(), gold.get_user_db_hash()
        if gerrs:
            gold_errors.append({"task_id": task_id, "trial": trial, "errors": gerrs})
        init_data, init_actions, _ = _initial_state(task)
        history = _to_messages(messages[key])
        snap = snapshots.get(key)
        reward = rewards.get(key, {})
        db_check = reward.get("db_check") or {}
        strict_result = {}
        for strict in strict_modes:
            item = {"strict": strict}
            try:
                env = get_environment()
                env.set_state(
                    initialization_data=init_data,
                    initialization_actions=init_actions,
                    message_history=history,
                    strict=strict,
                )
                pred_db, pred_user = env.get_db_hash(), env.get_user_db_hash()
                item.update(
                    status="ok",
                    pred_db=pred_db,
                    pred_user=pred_user,
                    snapshot_db_match=(snap is not None and pred_db == snap.get("upstream_db_hash")),
                    snapshot_user_match=(
                        snap is not None and pred_user == snap.get("upstream_user_db_hash")
                    ),
                    gold_vs_pred_match=(pred_db == gold_db and pred_user == gold_user),
                    record_db_match=db_check.get("db_match"),
                )
                if snap is not None:
                    item["snapshot_canonical_sha_match"] = (
                        sha256_canonical(_db_canon(snap.get("db"))) == snap.get("db_sha256")
                    )
            except Exception as exc:  # noqa: BLE001 - 严格重放不一致要如实记录
                item.update(status="error", error=type(exc).__name__, detail=str(exc)[:300])
            strict_result[str(strict)] = item
            per_trial.append({"task_id": task_id, "trial": trial, **item})
        tail.append(strict_result)

    # 结论：以每个 trial 的严格模式结果为准，逐条核验判据
    def summary_for(strict: bool) -> dict:
        rows = [r for r in per_trial if r["strict"] is strict]
        ok_rows = [r for r in rows if r["status"] == "ok"]
        return {
            "strict_replay": strict,
            "n_trials": len(rows),
            "replay_ok": len(ok_rows),
            "replay_errors": len(rows) - len(ok_rows),
            "snapshot_db_mismatch": sum(1 for r in ok_rows if not r["snapshot_db_match"]),
            "snapshot_user_mismatch": sum(1 for r in ok_rows if not r["snapshot_user_match"]),
            "snapshot_canonical_sha_mismatch": sum(
                1 for r in ok_rows if not r.get("snapshot_canonical_sha_match", False)
            ),
            "gold_vs_pred_vs_record_mismatch": sum(
                1
                for r in ok_rows
                if r["gold_vs_pred_match"] != r["record_db_match"]
            ),
            "db_component_pass": sum(1 for r in ok_rows if r["record_db_match"]),
        }

    summaries = {str(s): summary_for(s) for s in strict_modes}
    equivalence = None
    if len(strict_modes) == 2:
        a, b = strict_modes
        rows_a = {(r["task_id"], r["trial"]): r for r in per_trial if r["strict"] is a}
        rows_b = {(r["task_id"], r["trial"]): r for r in per_trial if r["strict"] is b}
        diff = [
            k
            for k in rows_a
            if rows_b.get(k, {}).get("status") != rows_a[k]["status"]
            or rows_b.get(k, {}).get("pred_db") != rows_a[k].get("pred_db")
            or rows_b.get(k, {}).get("pred_user") != rows_a[k].get("pred_user")
        ]
        equivalence = {"trials_compared": len(rows_a), "differing_trials": len(diff), "examples": diff[:10]}

    return {
        "tier": 1,
        "n_trials": len(messages),
        "summaries": summaries,
        "strict_mode_equivalence": equivalence,
        "gold_action_errors": {
            "n_trials_with_errors": len(gold_errors),
            "records": gold_errors,
        },
        "per_trial": per_trial,
    }


# --------------------------------------------------------------------------- #
# Tier②
# --------------------------------------------------------------------------- #


def replay_cached_reward(trace_path: Path, tier1: dict | None) -> dict:
    """用缓存 verdict 复算 reward；禁网 + stub judge。"""
    records = load_records(trace_path)
    grouped = group(records)

    default_socket = socket.socket
    network_attempts = {"n": 0}

    class BlockedSocket(default_socket):  # type: ignore[misc, valid-type]
        def __init__(self, *args, **kwargs):
            network_attempts["n"] += 1
            raise RuntimeError("Tier② 禁网：尝试创建 socket")

    socket.socket = BlockedSocket  # type: ignore[assignment]
    original_generate = None
    try:
        import tau2.evaluator.evaluator_nl_assertions as nl_eval

        def _stub_generate(**kwargs):  # pragma: no cover - 只作防火墙
            raise RuntimeError("Tier② 禁止重调 judge")

        original_generate = getattr(nl_eval, "generate", None)
        nl_eval.generate = _stub_generate

        cache: dict[str, dict] = {}
        missing: list[dict] = []
        duplicates: list[dict] = []
        for rec in grouped["assertion_eval"]:
            judge = rec.get("judge") or {}
            payload = {
                "run_id": rec.get("run_id"),
                "task_id": rec.get("task_id"),
                "trial": rec.get("trial"),
                "assertion_index": rec.get("assertion_index"),
                "assertion_text_sha256": rec.get("assertion_text_sha256"),
                "judge": {
                    "provider": judge.get("provider"),
                    "model": judge.get("model"),
                    "revision": judge.get("revision"),
                },
                "prompt_sha256": rec.get("prompt_sha256"),
            }
            missing_fields = [k for k, v in payload.items() if v is None]
            if missing_fields:
                missing.append(
                    {"task_id": rec.get("task_id"), "trial": rec.get("trial"), "assertion_index": rec.get("assertion_index"), "missing": missing_fields}
                )
                continue
            key = sha256_canonical(payload)
            if key in cache:
                duplicates.append({"key": key, "task_id": rec.get("task_id"), "trial": rec.get("trial")})
            cache[key] = {
                "cache_key": key,
                "payload": payload,
                "met": rec.get("met"),
                "justification": rec.get("justification"),
                "verdict_source": rec.get("verdict_source"),
            }

        cache_index_sha = sha256_canonical([cache[k] for k in sorted(cache)])
        verdicts_content_sha = verdicts_sha256(records)

        # 按 (task,trial) 汇总 NL 分量：无断言 → 1.0；有断言 → AND(met)
        nl_by_trial: dict[tuple[str, int], list[dict]] = defaultdict(list)
        for rec in grouped["assertion_eval"]:
            nl_by_trial[(str(rec["task_id"]), int(rec["trial"]))].append(rec)

        t1_db = {}
        if tier1:
            for row in tier1.get("per_trial", []):
                if row.get("strict") is True and row.get("status") == "ok":
                    t1_db[(str(row["task_id"]), int(row["trial"]))] = row

        per_trial = []
        for reward in grouped["reward"]:
            key = (str(reward["task_id"]), int(reward["trial"]))
            assertions = nl_by_trial.get(key, [])
            nl_component = (
                1.0 if not assertions else 1.0 if all(bool(a.get("met")) for a in assertions) else 0.0
            )
            db_component = (reward.get("db_check") or {}).get("db_reward")
            t1 = t1_db.get(key)
            recomputed_db = None
            if t1 is not None:
                recomputed_db = 1.0 if t1.get("gold_vs_pred_match") else 0.0
            breakdown = reward.get("reward_breakdown") or {}
            components = {
                "DB": db_component,
                "NL_ASSERTION": nl_component,
            }
            expected = 1.0
            for name in ("DB", "NL_ASSERTION"):
                value = components[name]
                if value is not None:
                    expected *= float(value)
            row = {
                "task_id": key[0],
                "trial": key[1],
                "reward": reward.get("reward"),
                "recomputed_reward": expected,
                "abs_diff": abs(float(reward.get("reward") or 0.0) - expected),
                "reward_basis": reward.get("reward_basis"),
                "db_component": db_component,
                "nl_component": nl_component,
                "n_assertions": len(assertions),
                "reward_breakdown": breakdown,
                "tier1_recomputed_db_component": recomputed_db,
                "tier1_db_agrees_with_record": (
                    None if recomputed_db is None else recomputed_db == float(db_component or 0.0)
                ),
            }
            per_trial.append(row)

        tasks: dict[str, list[float]] = defaultdict(list)
        for row in per_trial:
            tasks[row["task_id"]].append(float(row["recomputed_reward"]))
        task_tsr = {t: sum(v) / len(v) for t, v in tasks.items()}
        tsr = sum(task_tsr.values()) / len(task_tsr)
        pass3 = sum(1 for v in tasks.values() if len(v) >= 3 and all(x == 1.0 for x in v)) / len(tasks)

        diffs = [r for r in per_trial if r["abs_diff"] > 1e-9]
        return {
            "tier": 2,
            "n_scored": len(per_trial),
            "n_tasks": len(tasks),
            "cache_entries": len(cache),
            "cache_missing": missing,
            "cache_duplicates": duplicates,
            "cache_key_index_sha256": cache_index_sha,
            "verdicts_content_sha256": verdicts_content_sha,
            "verdict_source_values": dict(Counter(v.get("verdict_source") for v in cache.values())),
            "judge_calls_made": 0,
            "network_attempts": network_attempts["n"],
            "n_assertions": sum(len(v) for v in nl_by_trial.values()),
            "n_trials_with_assertions": len(nl_by_trial),
            "reward_diff_zero": len(diffs) == 0,
            "reward_diff_count": len(diffs),
            "reward_diff_examples": diffs[:10],
            "tsr_recomputed": tsr,
            "pass3_recomputed": pass3,
            "per_trial": per_trial,
        }
    finally:
        socket.socket = default_socket  # type: ignore[assignment]
        if original_generate is not None:
            nl_eval.generate = original_generate  # type: ignore[name-defined]


# --------------------------------------------------------------------------- #
# Tier③（仅准备/dry-run）
# --------------------------------------------------------------------------- #


def judge_prompt_plan(trace_path: Path, frozen: dict | None, execute: bool, cap_usd: float = 0.54) -> dict:
    from tau2.domains.retail.environment import get_tasks
    from tau2.evaluator.evaluator_nl_assertions import NLAssertionsEvaluator

    records = load_records(trace_path)
    grouped = group(records)
    messages = defaultdict(list)
    for rec in grouped["message"]:
        messages[msg_key(rec)].append(rec)
    judge_calls = {(str(r["task_id"]), int(r["trial"])): r for r in grouped["judge_call"]}
    tasks = {str(t.id): t for t in get_tasks(None)}

    captured: dict[tuple[str, int], dict] = {}

    class _Captured(Exception):
        pass

    import tau2.evaluator.evaluator_nl_assertions as nl_eval

    original = nl_eval.generate

    def _capture(**kwargs):
        captured[current_key[0]] = kwargs  # type: ignore[index]
        raise _Captured()

    nl_eval.generate = _capture
    current_key: list[tuple[str, int]] = [("", 0)]
    plans = []
    try:
        for rec in grouped["reward"]:
            key = (str(rec["task_id"]), int(rec["trial"]))
            task = tasks[key[0]]
            criteria = task.evaluation_criteria
            assertions = (criteria.nl_assertions if criteria else None) or []
            if not assertions or key not in judge_calls:
                continue
            current_key[0] = key
            try:
                NLAssertionsEvaluator.evaluate_nl_assertions(
                    _to_messages(messages[key]), assertions
                )
            except _Captured:
                pass
            kwargs = captured.get(key)
            if kwargs is None:
                plans.append({"task_id": key[0], "trial": key[1], "status": "capture_failed"})
                continue
            full_sha = _digest(kwargs["messages"])
            system_sha = _digest(kwargs["messages"], system_only=True)
            trace_sha = judge_calls[key].get("prompt_sha256")
            plans.append(
                {
                    "task_id": key[0],
                    "trial": key[1],
                    "n_assertions": len(assertions),
                    "captured_model": kwargs.get("model"),
                    "captured_args": {k: v for k, v in kwargs.items() if k not in {"messages", "model"}},
                    "full_prompt_sha256": full_sha,
                    "system_prompt_sha256": system_sha,
                    "trace_prompt_sha256": trace_sha,
                    "prompt_sha_match": full_sha == trace_sha,
                    "user_prompt_chars": len(
                        next(m for m in kwargs["messages"] if getattr(m, "role", None) == "user").content
                    ),
                }
            )
    finally:
        nl_eval.generate = original

    return tier3_plan_report(plans, grouped["judge_call"], frozen, cap_usd, execute)


def tier3_plan_report(
    plans: list[dict],
    judge_records: Iterable[dict],
    frozen: dict | None,
    cap_usd: float,
    execute: bool,
) -> dict:
    """汇总 Tier③ dry-run 计划；预算护栏必须使用调用方传入的 cap_usd。"""
    calls = len(plans)
    assertions = sum(p.get("n_assertions", 0) for p in plans)
    actual_cost = sum(float(r.get("cost_usd") or 0.0) for r in judge_records)
    cap = cap_usd
    judge_block = (frozen or {}).get("judges", {}).get("nl_assertions", {})
    frozen_prompt_sha = judge_block.get("prompt_sha256")
    system_shas = {p.get("system_prompt_sha256") for p in plans if p.get("system_prompt_sha256")}
    return {
        "tier": 3,
        "mode": "execute" if execute else "dry_run",
        "executed": False,
        "n_calls_planned": calls,
        "n_assertions": assertions,
        "full_prompt_sha_match": sum(1 for p in plans if p.get("prompt_sha_match")),
        "prompt_sha_mismatch": [p for p in plans if p.get("prompt_sha_match") is False],
        "system_prompt_sha256": sorted(system_shas),
        "system_prompt_sha_constant": len(system_shas) == 1,
        "frozen_prompt_sha256": frozen_prompt_sha,
        "system_sha_matches_frozen": (
            None if frozen_prompt_sha is None else sorted(system_shas) == [frozen_prompt_sha]
        ),
        "estimated_cost_usd": round(actual_cost, 7),
        "cap_usd": cap,
        "cap_ok": actual_cost <= cap,
        "judge_model": judge_block.get("model"),
        "note": (
            "dry-run 只抓官方 prompt 并校验 sha256，未调用任何付费模型。"
            "trace 的 judge_call.prompt_sha256 是**全 prompt**摘要；frozen 的 judges.prompt_sha256 "
            "按 judge.py:judge_record 是 **system prompt** 摘要，两者不同，补 frozen 时须写 system 口径。"
        ),
        "plans": plans,
    }


# --------------------------------------------------------------------------- #
# Tier③ 执行（付费，需预算批准）
# --------------------------------------------------------------------------- #


def _pricing_cost(pricing: dict, input_tokens, output_tokens) -> float | None:
    if input_tokens is None or output_tokens is None:
        return None
    model = pricing["models"]["zai.glm-5"]
    return (
        float(input_tokens) / 1e6 * float(model["input_per_1m"])
        + float(output_tokens) / 1e6 * float(model["output_per_1m"])
    )


def execute_judge_recheck(
    trace_path: Path,
    frozen: dict | None,
    cap_usd: float,
    *,
    out_path: Path,
    evidence_path: Path,
) -> dict:
    import yaml

    from retail_lab.judge import apply_judge_override, judge_calls
    from tau2.domains.retail.environment import get_tasks
    from tau2.evaluator.evaluator_nl_assertions import NLAssertionsEvaluator

    pricing_path = REPO_ROOT / "configs" / "pricing.yaml"
    pricing_text = pricing_path.read_text(encoding="utf-8")
    pricing = yaml.safe_load(pricing_text)
    pricing_sha = sha256_text(pricing_text)

    frozen_inner = (frozen or {}).get("frozen", {})
    judge_frozen = (frozen_inner.get("judges") or {}).get("nl_assertions") or {}
    override = apply_judge_override(
        model=judge_frozen.get("model") or "anthropic/zai.glm-5",
        args=judge_frozen.get("args") or {"api_base": "http://127.0.0.1:8787", "reasoning_effort": "low"},
        base_url=(judge_frozen.get("args") or {}).get("api_base") or "http://127.0.0.1:8787",
        revision=judge_frozen.get("revision") or "unknown",
    )

    records = load_records(trace_path)
    trace_canonical_sha = compute_trace_sha256(records)
    expected_trace_sha = ((frozen or {}).get("finish") or {}).get("trace_sha256")
    if expected_trace_sha and trace_canonical_sha != expected_trace_sha:
        raise RuntimeError(
            f"trace canonical sha mismatch: {trace_canonical_sha} != {expected_trace_sha}"
        )
    grouped = group(records)
    messages = defaultdict(list)
    for rec in grouped["message"]:
        messages[msg_key(rec)].append(rec)
    judge_calls_trace = {(str(r["task_id"]), int(r["trial"])): r for r in grouped["judge_call"]}
    tasks = {str(t.id): t for t in get_tasks(None)}
    baseline = {
        (str(r["task_id"]), int(r["trial"]), int(r["assertion_index"])): r
        for r in grouped["assertion_eval"]
    }

    run_records = grouped.get("run", [])
    run_scope = {
        "run_ids": sorted({r.get("run_id") for r in run_records if r.get("run_id")}),
        "trace_sha256": trace_canonical_sha,
        "trace_file_sha256": sha256_text(trace_path.read_text(encoding="utf-8")),
        "frozen_trace_sha256": expected_trace_sha,
        "task_split": "retail50 (frozen)",
        "n_tasks_expected": 50,
        "trials": [0, 1, 2],
        "n_scored_expected": 150,
        "scope": "只重跑 NL_ASSERTION judge；不重跑 agent/user simulator；不改 M1-2 reward",
    }

    calls: list[dict] = []
    flips: list[dict] = []
    errors: list[dict] = []
    cost_total = 0.0
    aborted = False

    for rec in grouped["reward"]:
        key = (str(rec["task_id"]), int(rec["trial"]))
        task = tasks[key[0]]
        criteria = task.evaluation_criteria
        assertions = (criteria.nl_assertions if criteria else None) or []
        if not assertions or key not in judge_calls_trace:
            continue

        before = len(judge_calls())
        try:
            checks = NLAssertionsEvaluator.evaluate_nl_assertions(
                _to_messages(messages[key]), assertions
            )
            new_calls = judge_calls()[before:]
            if len(new_calls) != 1:
                raise RuntimeError(f"expected 1 judge call, got {len(new_calls)}")
            call = new_calls[0]
            actual_cost = _pricing_cost(
                pricing, call.get("prompt_tokens"), call.get("completion_tokens")
            )
            if actual_cost is None:
                raise RuntimeError("judge token usage missing; refusing to continue without cost")
            cost_total += actual_cost
            by_text = {c.nl_assertion: c for c in checks}
            per_assertion = []
            for idx, text in enumerate(assertions):
                if text not in by_text:
                    raise RuntimeError(f"assertion {idx} missing from judge response")
                check = by_text[text]
                old = baseline.get((key[0], key[1], idx))
                new_met = bool(check.met)
                old_met = None if old is None else bool(old.get("met"))
                per_assertion.append(
                    {
                        "assertion_index": idx,
                        "assertion_text": text,
                        "old_met": old_met,
                        "new_met": new_met,
                        "justification": check.justification,
                    }
                )
                if old_met is not None and old_met != new_met:
                    flips.append(
                        {
                            "task_id": key[0],
                            "trial": key[1],
                            "assertion_index": idx,
                            "assertion_text": text,
                            "direction": "false_to_true" if new_met else "true_to_false",
                            "old_met": old_met,
                            "new_met": new_met,
                            "old_justification": old.get("justification"),
                            "new_justification": check.justification,
                        }
                    )
            calls.append(
                {
                    "task_id": key[0],
                    "trial": key[1],
                    "n_assertions": len(assertions),
                    "prompt_sha256": call.get("prompt_sha256"),
                    "system_prompt_sha256": call.get("system_prompt_sha256"),
                    "trace_prompt_sha256": judge_calls_trace[key].get("prompt_sha256"),
                    "prompt_sha_match": call.get("prompt_sha256")
                    == judge_calls_trace[key].get("prompt_sha256"),
                    "requested_model": call.get("requested_model"),
                    "response_model": call.get("response_model"),
                    "prompt_tokens": call.get("prompt_tokens"),
                    "completion_tokens": call.get("completion_tokens"),
                    "reasoning_effort": call.get("reasoning_effort"),
                    "cost_usd": round(actual_cost, 10),
                    "assertions": per_assertion,
                }
            )
            if cost_total > cap_usd:
                aborted = True
                errors.append({"error": "budget_cap_exceeded", "cost_total": cost_total})
                break
        except Exception as exc:  # noqa: BLE001 - 逐条记录，不掩盖
            errors.append(
                {
                    "task_id": key[0],
                    "trial": key[1],
                    "error": type(exc).__name__,
                    "message": str(exc),
                }
            )
            break

    system_shas = sorted({c["system_prompt_sha256"] for c in calls if c["system_prompt_sha256"]})
    result = {
        "tier": 3,
        "mode": "execute",
        "executed": not aborted and not errors,
        "aborted": aborted,
        "judge": {
            "provider": override.get("provider"),
            "model": override.get("model"),
            "revision": override.get("revision"),
            "args": override.get("args"),
            "is_upstream_default": override.get("is_upstream_default"),
            "upstream_original": override.get("upstream_original"),
            "api_key_source": override.get("api_key_source"),
            "code_commit": override.get("code_commit"),
            "system_prompt_sha256": system_shas,
            "frozen_prompt_sha256": judge_frozen.get("prompt_sha256"),
        },
        "pricing": {
            "version": pricing.get("version"),
            "file_sha256": pricing_sha,
            "effective_date": pricing.get("effective_date"),
        },
        "run_scope": run_scope,
        "cap_usd": cap_usd,
        "cost_usd": round(cost_total, 10),
        "cost_cny": round(cost_total * 7.25, 4),
        "cap_ok": cost_total <= cap_usd,
        "n_calls": len(calls),
        "n_assertions": sum(c["n_assertions"] for c in calls),
        "n_errors": len(errors),
        "errors": errors,
        "prompt_sha_match": sum(1 for c in calls if c["prompt_sha_match"]),
        "system_prompt_sha_constant": len(system_shas) == 1,
        "flip_count": len(flips),
        "flip_rate": round(len(flips) / max(1, sum(c["n_assertions"] for c in calls)), 6),
        "flips_by_direction": dict(Counter(f["direction"] for f in flips)),
        "flips": flips,
        "calls": calls,
    }
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    evidence_path.write_text(
        json.dumps(
            {
                "purpose": "M1-3 tier③ judge recheck metadata",
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "judge": result["judge"],
                "pricing": result["pricing"],
                "run_scope": run_scope,
                "budget_cap_usd": cap_usd,
                "note": (
                    "不修改 experiments/m1-A-001/frozen.json；frozen 的 judges.prompt_sha256 "
                    "取 system 口径，本文件记录重评实际生效值。"
                ),
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    return result


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #


def main() -> int:
    parser = argparse.ArgumentParser(description="M1-3 三层复算（trace 只读）")
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--frozen", type=Path)
    parser.add_argument("--judge-evidence", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--tiers", default="1,2,3")
    parser.add_argument("--strict", choices=["true", "false", "both"], default="both")
    parser.add_argument("--execute-tier3", action="store_true")
    parser.add_argument("--cap-usd", type=float, default=0.54)
    parser.add_argument("--judge-out", type=Path)
    parser.add_argument("--evidence-out", type=Path)
    args = parser.parse_args()

    tiers = {t.strip() for t in args.tiers.split(",") if t.strip()}
    strict_modes = [True, False] if args.strict == "both" else [args.strict == "true"]
    frozen = json.loads(args.frozen.read_text(encoding="utf-8")) if args.frozen else None
    evidence = (
        json.loads(args.judge_evidence.read_text(encoding="utf-8"))
        if args.judge_evidence
        else None
    )

    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "trace": str(args.trace),
        "frozen": str(args.frozen) if args.frozen else None,
        "tiers": sorted(tiers),
    }
    t1 = None
    if "1" in tiers:
        t1 = replay_db(args.trace, strict_modes)
        report["tier1"] = t1
    if "2" in tiers:
        report["tier2"] = replay_cached_reward(args.trace, t1)
    if "3" in tiers:
        if args.execute_tier3:
            from retail_lab.judge import apply_judge_override

            jf = ((frozen or {}).get("frozen", {}).get("judges") or {}).get("nl_assertions") or {}
            override = apply_judge_override(
                model=jf.get("model") or "anthropic/zai.glm-5",
                args=jf.get("args") or {"api_base": "http://127.0.0.1:8787", "reasoning_effort": "low"},
                base_url=(jf.get("args") or {}).get("api_base") or "http://127.0.0.1:8787",
                revision=jf.get("revision") or "unknown",
            )
            pre = judge_prompt_plan(args.trace, frozen, False, args.cap_usd)
            expected_system = (
                (evidence or {}).get("judge_template", {}).get("prompt_sha256_expected_value")
                or jf.get("prompt_sha256")
            )
            pre_ok = (
                pre["n_calls_planned"] == 48
                and pre["n_assertions"] == 81
                and pre["full_prompt_sha_match"] == 48
                and pre["system_prompt_sha_constant"]
                and pre["system_prompt_sha256"] == [expected_system]
                and pre["estimated_cost_usd"] <= args.cap_usd
            )
            report["tier3_precheck"] = {
                "n_calls_planned": pre["n_calls_planned"],
                "n_assertions": pre["n_assertions"],
                "full_prompt_sha_match": pre["full_prompt_sha_match"],
                "system_prompt_sha256": pre["system_prompt_sha256"],
                "expected_system_prompt_sha256": expected_system,
                "estimated_cost_usd": pre["estimated_cost_usd"],
                "cap_usd": args.cap_usd,
                "ok": pre_ok,
                "judge_override": {
                    "model": override.get("model"),
                    "provider": override.get("provider"),
                    "args": override.get("args"),
                    "api_key_present": override.get("api_key_present"),
                    "api_key_source": override.get("api_key_source"),
                },
            }
            if not pre_ok:
                print("PRECHECK_FAILED:", json.dumps(report["tier3_precheck"], ensure_ascii=False))
                return 2
            out = args.judge_out or (REPO_ROOT / "experiments/m1-3/m1-A-001-judge-recheck.json")
            ev = args.evidence_out or (REPO_ROOT / "experiments/m1-3/judge_recheck_evidence.json")
            report["tier3"] = execute_judge_recheck(
                args.trace, frozen, args.cap_usd, out_path=out, evidence_path=ev
            )
        else:
            report["tier3"] = judge_prompt_plan(args.trace, frozen, False, args.cap_usd)

    if evidence and "tier2" in report:
        expected = (evidence.get("verdicts") or {}).get("canonical_sha256")
        actual = report["tier2"]["verdicts_content_sha256"]
        report["sidecar_check"] = {
            "judge_evidence_verdicts_sha256": expected,
            "recomputed_verdicts_sha256": actual,
            "match": expected == actual,
            "judge_evidence_prompt_sha256": (evidence.get("judge_template") or {}).get("prompt_sha256_expected_value"),
            "recomputed_system_prompt_sha256": report.get("tier3", {}).get("system_prompt_sha256"),
        }

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({k: v for k, v in report.items() if k not in {"tier1", "tier2", "tier3"}}, ensure_ascii=False))
    if t1:
        print("tier1 summaries:", json.dumps(t1["summaries"], ensure_ascii=False))
        print("tier1 strict equivalence:", json.dumps(t1["strict_mode_equivalence"], ensure_ascii=False))
        print("tier1 gold action error trials:", t1["gold_action_errors"]["n_trials_with_errors"])
    if "tier2" in report:
        t2 = report["tier2"]
        print(
            "tier2:",
            json.dumps(
                {
                    k: t2[k]
                    for k in (
                        "n_scored",
                        "cache_entries",
                        "cache_missing_count",
                        "reward_diff_count",
                        "tsr_recomputed",
                        "pass3_recomputed",
                        "judge_calls_made",
                        "network_attempts",
                    )
                    if k in t2
                },
                ensure_ascii=False,
            ),
            "missing_entries:",
            len(t2["cache_missing"]),
        )
    if "sidecar_check" in report:
        print("sidecar check:", json.dumps(report["sidecar_check"], ensure_ascii=False))
    if "tier3" in report:
        t3 = report["tier3"]
        keys = (
            "mode",
            "executed",
            "aborted",
            "n_calls",
            "n_assertions",
            "n_errors",
            "cost_usd",
            "cost_cny",
            "cap_ok",
            "prompt_sha_match",
            "flip_count",
            "flip_rate",
            "flips_by_direction",
            "n_calls_planned",
            "full_prompt_sha_match",
            "system_prompt_sha256",
            "system_sha_matches_frozen",
            "estimated_cost_usd",
        )
        print("tier3:", json.dumps({k: t3[k] for k in keys if k in t3}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
