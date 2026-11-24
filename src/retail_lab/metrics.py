"""指标计算骨架（M0-5b）：从 `trace.jsonl` 机械复算 M0-5a 定义的口径。

设计要点（为什么这么写）

1. **官方判定逻辑零修改**：`is_successful` / `pass_hat_k` 直接 `from tau2.metrics.agent_metrics
   import ...`，不复制、不改写、不加容差。官方 `AgentMetrics.compute_metrics` 吃的是上游
   `Results` 对象（`SimulationRun` 列表），我们的数据是 M0-4 的 trace 记录，所以只复用
   **判定与公式**，不调用它的整条汇总管线；`tests/test_metrics.py` 里有一条对拍用例
   用同一批样本手算官方公式。
2. **TSR ≡ 官方 `pass_hat_1` 的任务 macro**：逐任务 `success_count / num_trials`，再对
   在场任务取算术平均（`agent_metrics.py:240-244`）。不是 pooled。pooled 值单独给，
   标注「附注，不得当 TSR」。
3. **分母剔除 `infrastructure_error`**：只剔这一类；`max_steps` / `too_many_errors` 的
   `reward=0.0` 留在分母（它们是真失败）。被剔的轨迹单列 `error_trials`，全被剔的任务
   进 `excluded_tasks`、不记 0。
4. **缺失一律 null，不补 0**：token / cost / latency 任一来源缺失即 `None`；
   judge 类过程指标（工具语义、政策违规、虚假承诺、过度拒绝、回复质量、judge 翻转率）
   当前**未实现**，显式写进 `unmeasured` 并附原因，不留空、不估算。
5. 百分位用**线性插值**（`numpy.percentile` 默认 `method="linear"`），与
   `docs/EXPERIMENTS.md` 一致；样本 n<100 不报 P95。
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Sequence

from tau2.metrics.agent_metrics import is_successful, pass_hat_k

from retail_lab.trace import TraceValidationError, validate_trace

# 过程指标里「需要 judge + 人工标注」的那批：显式标未测，不在本模块实现。
UNMEASURED_JUDGE_METRICS: dict[str, str] = {
    "tool_semantic_accuracy": "需官方 judges/tool_use.py + 人工 κ 校准（M4 前未测）",
    "policy_violation_rate": "需自建 judge + 人工 κ 校准（M4 前未测）",
    "false_promise_rate": "需自建 judge + 人工 κ 校准（M4 前未测）",
    "over_refusal_rate": "需自建 judge + 人工 κ 校准（M4 前未测）",
    "response_quality": "需 rubric + LLM judge + 人工抽检（M4 前未测）",
    "judge_flip_rate": "需冻结 judge 重评一遍才有翻转率（M1-3 档③，未测）",
}

VALID_LATENCY_NOTE = (
    "P95 的代码路径保留，但 n≥100 才启用（M0 的 smoke 样本 n=1–5，M2 前补足；"
    "当前一律不报 P95，先报 p50/p90）"
)


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #


def percentile(values: Sequence[float], q: float) -> float | None:
    """线性插值分位数（与 numpy.percentile 默认 method='linear' 同式）。"""
    xs = sorted(float(v) for v in values if v is not None)
    if not xs:
        return None
    if len(xs) == 1:
        return xs[0]
    k = (len(xs) - 1) * (q / 100.0)
    lo = math.floor(k)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def _mean(values: Iterable[float]) -> float | None:
    xs = [v for v in values if v is not None]
    return statistics.fmean(xs) if xs else None


def _sum(values: Iterable[float]) -> float | None:
    xs = [v for v in values if v is not None]
    return math.fsum(xs) if xs else None


def _ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


# --------------------------------------------------------------------------- #
# 分桶
# --------------------------------------------------------------------------- #


def _bucket(records: Sequence[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for record in records:
        out.setdefault(record.get("record_kind", "?"), []).append(record)
    return out


def _run_meta(records: Sequence[dict]) -> dict:
    for record in records:
        if record.get("record_kind") == "run_meta":
            return record
    raise ValueError("trace 缺少 run_meta 记录")


def _key(record: dict) -> tuple[str, int]:
    return str(record.get("task_id")), int(record.get("trial") or 0)


# --------------------------------------------------------------------------- #
# 结果层（gate reward 的那部分）
# --------------------------------------------------------------------------- #


def compute_metrics(
    records: Sequence[dict],
    *,
    k_values: Sequence[int] = (1, 3),
    latency_percentiles: Sequence[float] = (50, 90),
) -> dict:
    """从一条 run 的 trace 记录计算指标（M0-5a 口径）。

    前置条件：`records` **必须先过 `retail_lab.trace.validate_trace()`**（V1–V14）。
    本函数只做统计，不重复做结构校验；喂进未校验的 trace 属于调用方错误。

    **有意偏离官方的一处**（M-2，Evaluator 核验）：空集或全部被 infra 剔除时，
    本函数给出 `null` / `N/A`（「不可测」），而官方 `AgentMetrics` 在同样输入上
    给 `avg_reward=0.0`。原因是把「没有可评估样本」写成 0 会让 M1 报告把
    「跑挂了」和「确实全错」混为一谈。**引用官方数字时必须在报告里声明这一差异**，
    不得把本模块的 `null` 与官方 `0.0` 混排在同一张表里不做说明。

    成本语义（M-3）：judge **0 次调用且 0 条断言评估** ⇒ judge 成本记 `0.0`
    （确实没花 judge 的钱），tokens 记 `null`（没有数据）；只有「本该有 judge 数据
    却缺失」（有调用但 `cost_usd` 为 null）才让 judge 成本与总价保持 `null`。
    """
    run_meta = _run_meta(records)
    kinds = _bucket(records)
    rewards = kinds.get("reward", [])
    errors = kinds.get("error", [])
    messages = kinds.get("message", [])
    judge_calls = kinds.get("judge_call", [])
    assertion_evals = kinds.get("assertion_eval", [])

    infra_errors = [e for e in errors if e.get("kind") == "infrastructure_error"]
    other_errors = [e for e in errors if e.get("kind") != "infrastructure_error"]

    task_ids = [str(t) for t in run_meta.get("task_ids", [])]
    declared_trials = int(run_meta.get("num_trials") or 1)
    expected = {(task_id, trial) for task_id in task_ids for trial in range(declared_trials)}

    # 有效轨迹 = 有 reward 的轨迹；infra error 剔除，其它 error（simulation_error 等）单列。
    by_task: dict[str, list[dict]] = {task_id: [] for task_id in task_ids}
    for reward in rewards:
        task_id, _ = _key(reward)
        by_task.setdefault(task_id, []).append(reward)

    per_task: dict[str, dict] = {}
    for task_id in task_ids:
        rows = by_task.get(task_id, [])
        n_trials = len(rows)
        success_count = sum(1 for r in rows if is_successful(float(r.get("reward") or 0.0)))
        per_task[task_id] = {
            "n_trials": n_trials,
            "success_count": success_count,
            "pass_hat_1": (success_count / n_trials) if n_trials else None,
            "avg_reward": _mean(_num(r.get("reward")) for r in rows),
        }

    present_tasks = [t for t in task_ids if per_task[t]["n_trials"] > 0]
    excluded_tasks = [t for t in task_ids if per_task[t]["n_trials"] == 0]
    tsr = _mean(per_task[t]["pass_hat_1"] for t in present_tasks)

    # pass^k：官方函数要求 (num_trials >= k) 且逐任务 trials 数一致；不满足记 N/A，不记 0。
    pass_hat_ks: dict[str, float | str | None] = {}
    for k in k_values:
        per_task_k: list[float] = []
        for task_id in present_tasks:
            n_trials = per_task[task_id]["n_trials"]
            if n_trials < k:
                per_task_k = []
                break
            per_task_k.append(
                pass_hat_k(n_trials, per_task[task_id]["success_count"], k)
            )
        pass_hat_ks[f"pass^{k}"] = (
            _mean(per_task_k)
            if per_task_k
            else (
                f"N/A（trials<k 不报：官方 get_metrics_df 在管线里把 max_k 收紧到"
                f" min trials，不 raise、也不记 0；本 run 有任务 trial 数 < k={k}）"
            )
        )
        for task_id in present_tasks:
            n_trials = per_task[task_id]["n_trials"]
            per_task[task_id][f"pass_hat_{k}"] = (
                pass_hat_k(n_trials, per_task[task_id]["success_count"], k)
                if n_trials >= k
                else None
            )

    valid_n = len(rewards)
    successes = sum(1 for r in rewards if is_successful(float(r.get("reward") or 0.0)))
    pooled = (successes / valid_n) if valid_n else None

    # 分量（诊断，不单列为 accuracy）
    db_pass = sum(
        1
        for r in rewards
        if (_num((r.get("reward_breakdown") or {}).get("DB")) or 0.0) >= 1 - 1e-6
    )
    nl_pass = sum(
        1
        for r in rewards
        if (_num((r.get("reward_breakdown") or {}).get("NL_ASSERTION")) or 0.0) >= 1 - 1e-6
    )
    nl_trials = sum(
        1 for r in rewards if (r.get("reward_breakdown") or {}).get("NL_ASSERTION") is not None
    )
    communicate_null = sum(
        1 for r in rewards if not (r.get("reward_breakdown") or {}).get("COMMUNICATE")
    )

    # 成本 / token（按角色；缺失为 null）
    cost_by_role = {role: None for role in ("agent", "user_simulator", "judge")}
    tokens_by_role = {role: None for role in ("agent", "user_simulator", "judge")}
    for role in ("agent", "user_simulator"):
        role_msgs = [m for m in messages if m.get("actor") == role]
        cost_by_role[role] = _sum(_num(m.get("cost_usd")) for m in role_msgs)
        tokens_by_role[role] = {
            "input_tokens": sum(int((m.get("usage") or {}).get("input_tokens") or 0) for m in role_msgs)
            if role_msgs
            else None,
            "output_tokens": sum(int((m.get("usage") or {}).get("output_tokens") or 0) for m in role_msgs)
            if role_msgs
            else None,
            "cached_input_tokens": sum(
                int((m.get("usage") or {}).get("cached_input_tokens") or 0) for m in role_msgs
            )
            if role_msgs
            else None,
        }
    # judge 成本：有调用就求和（单价缺失 ⇒ null）；完全没有 judge 活动 ⇒ 0.0（M-3）
    if judge_calls:
        cost_by_role["judge"] = _sum(_num(c.get("cost_usd")) for c in judge_calls)
    elif not assertion_evals:
        cost_by_role["judge"] = 0.0  # 无 judge 调用（该题无断言），成本确实为 0
    else:
        cost_by_role["judge"] = None  # 有断言评估却没有调用记录 ⇒ 数据缺失，不补 0
    tokens_by_role["judge"] = (
        {
            "input_tokens": sum(int(c.get("input_tokens") or 0) for c in judge_calls),
            "output_tokens": sum(int(c.get("output_tokens") or 0) for c in judge_calls),
            "cached_input_tokens": None,
        }
        if judge_calls
        else None
    )
    # 任一角色成本缺失 ⇒ 总价 null（不得用「已知角色求和」冒充总价）
    cost_total = (
        math.fsum(cost_by_role.values())
        if all(v is not None for v in cost_by_role.values())
        else None
    )
    per_scored = (cost_total / valid_n) if (cost_total is not None and valid_n) else None
    per_success = (cost_total / successes) if (cost_total is not None and successes) else None

    # 过程：工具调用
    tool_calls = 0
    tool_calls_by_name: dict[str, int] = {}
    for message in messages:
        for call in message.get("tool_calls") or []:
            tool_calls += 1
            name = str((call or {}).get("name") or "?")
            tool_calls_by_name[name] = tool_calls_by_name.get(name, 0) + 1
    tool_messages = [m for m in messages if m.get("role") == "tool"]
    rejected = sum(1 for m in tool_messages if m.get("execution_status") == "rejected")
    executed = [m for m in tool_messages if m.get("execution_status") == "executed"]
    tool_errors = sum(1 for m in executed if m.get("tool_error"))
    tool_ok = sum(1 for m in executed if not m.get("tool_error"))
    tool_calls_per_traj = [
        len([
            call
            for m in messages
            if m.get("actor") == "agent" and _key(m) == (task_id, trial)
            for call in (m.get("tool_calls") or [])
        ])
        for task_id in task_ids
        for trial in range(declared_trials)
        if (task_id, trial) in {_key(r) for r in rewards}
    ]

    # 过程：延迟（wall = 同 trial 首末消息时间差；另给逐消息生成时长之和）
    wall_s: list[float] = []
    gen_s: list[float] = []
    for task_id, trial in sorted({_key(r) for r in rewards}):
        ts = [
            t
            for t in (_ts(m.get("timestamp")) for m in messages if _key(m) == (task_id, trial))
            if t is not None
        ]
        if len(ts) >= 2:
            wall_s.append((ts[-1] - ts[0]).total_seconds())
        gen_s.extend(
            float(m["generation_time_seconds"])
            for m in messages
            if _key(m) == (task_id, trial) and m.get("generation_time_seconds")
        )

    return {
        "run_id": run_meta.get("run_id"),
        "exp_id": run_meta.get("exp_id"),
        "group": run_meta.get("group"),
        "task_split": run_meta.get("task_split"),
        "trace_sha256": run_meta.get("trace_sha256"),
        "n_tasks": len(task_ids),
        "num_trials": declared_trials,
        "n_expected_trials": len(expected),
        "n_valid_trials": valid_n,
        "n_infra_error_trials": len(infra_errors),
        "n_other_error_records": len(other_errors),
        "excluded_tasks": excluded_tasks,
        "per_task": per_task,
        # 结果主指标
        "tsr": tsr,  # ≡ 官方 pass_hat_1 任务 macro
        "tsr_definition": "官方 pass_hat_1（任务 macro）；分母剔除 infrastructure_error",
        "pass_hat_k": pass_hat_ks,
        "avg_reward": _mean(_num(r.get("reward")) for r in rewards),
        "pooled_success_rate": pooled,
        "pooled_note": "附注：pooled 成功率（成功轨迹/有效轨迹），不得当 TSR 报",
        "successes": successes,
        "db_component_pass": db_pass,
        "nl_assertion_pass": nl_pass,
        "nl_assertion_trials": nl_trials,
        "communicate_checks_null": communicate_null,
        # 过程主指标
        "cost_by_role_usd": cost_by_role,
        "cost_total_usd": cost_total,
        "cost_per_scored_trial_usd": per_scored,
        "cost_per_success_usd": per_success if successes else "N/A（successes=0）",
        "tokens_by_role": tokens_by_role,
        "judge_calls": len(judge_calls),
        "assertion_evals": len(assertion_evals),
        "tool_calls": tool_calls,
        "tool_calls_by_name": tool_calls_by_name,
        "tool_calls_per_traj": {
            "mean": _mean(tool_calls_per_traj),
            "p50": percentile(tool_calls_per_traj, 50),
            "p90": percentile(tool_calls_per_traj, 90),
        },
        "tool_calls_per_step": (
            sum(len(m.get("tool_calls") or []) for m in messages if m.get("actor") == "agent")
            / len([m for m in messages if m.get("actor") == "agent"])
            if any(m.get("actor") == "agent" for m in messages)
            else None
        ),
        "tool_execution": {
            "executed": len(executed),
            "executed_ok": tool_ok,
            "executed_error": tool_errors,
            "rejected": rejected,
            "success_rate": (tool_ok / len(executed)) if executed else None,
        },
        "latency_s": {
            "wall_s": {f"p{int(q)}": percentile(wall_s, q) for q in latency_percentiles},
            "wall_mean_s": _mean(wall_s),
            "message_generation_mean_s": _mean(gen_s),
            "n": len(wall_s),
            "note": f"wall=同 trial 首末消息时间差（不含 judge）；{VALID_LATENCY_NOTE}",
        },
        "unmeasured": dict(UNMEASURED_JUDGE_METRICS),
    }


# --------------------------------------------------------------------------- #
# 输出
# --------------------------------------------------------------------------- #


def _fmt(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, float):
        return f"{value:.4f}" if abs(value) < 1e3 else f"{value:.1f}"
    return str(value)


def format_report(metrics: dict) -> str:
    """人读摘要；细节看 `--json`。"""
    lines = [
        f"run_id={metrics['run_id']} exp_id={metrics['exp_id']} group={metrics['group']} split={metrics['task_split']}",
        f"trace_sha256={metrics['trace_sha256']}",
        "",
        "结果层（gate reward）",
        f"  TSR = {_fmt(metrics['tsr'])}  （官方 pass_hat_1 任务 macro）",
        "  pass^k: "
        + ", ".join(f"{k}={_fmt(v)}" for k, v in metrics["pass_hat_k"].items()),
        f"  avg_reward = {_fmt(metrics['avg_reward'])}; pooled = {_fmt(metrics['pooled_success_rate'])}（附注，不当 TSR）",
        f"  有效 trials = {metrics['n_valid_trials']}，infra error 剔除 = {metrics['n_infra_error_trials']}，excluded_tasks = {metrics['excluded_tasks'] or '[]'}",
        f"  分量：DB 通过 {metrics['db_component_pass']}，NL_ASSERTION 通过 {metrics['nl_assertion_pass']}/{metrics['nl_assertion_trials']}，communicate_checks 为 null {metrics['communicate_checks_null']} 条",
        "",
        "过程层（诊断，不 gate）",
        f"  cost_total_usd = {_fmt(metrics['cost_total_usd'])}"
        f"（agent {_fmt(metrics['cost_by_role_usd']['agent'])} / user {_fmt(metrics['cost_by_role_usd']['user_simulator'])} / judge {_fmt(metrics['cost_by_role_usd']['judge'])}）",
        f"  cost_per_scored = {_fmt(metrics['cost_per_scored_trial_usd'])}; cost_per_success = {_fmt(metrics['cost_per_success_usd'])}",
        f"  judge_calls = {metrics['judge_calls']}；assertion_evals = {metrics['assertion_evals']}",
        f"  tool_calls = {metrics['tool_calls']}（每轨迹 mean {_fmt(metrics['tool_calls_per_traj']['mean'])} / "
        f"p50 {_fmt(metrics['tool_calls_per_traj']['p50'])} / p90 {_fmt(metrics['tool_calls_per_traj']['p90'])}）",
        f"  tool_execution = {json.dumps(metrics['tool_execution'], ensure_ascii=False)}",
        f"  latency = {json.dumps(metrics['latency_s'], ensure_ascii=False)}",
        "",
        "未测（judge 类，显式不留空）",
    ]
    for name, reason in metrics["unmeasured"].items():
        lines.append(f"  {name}: 未测 —— {reason}")
    return "\n".join(lines)


def load_records(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class MetricInputError(ValueError):
    """输入 trace 不足以出数（结构失败或记录越过 run 作用域）。"""


def check_reward_task_scope(records: list[dict]) -> None:
    """`reward` 的 `task_id` 必须落在 `run_meta.task_ids` 内（M0-5b MINOR 4）。

    拼接过的 trace、或把别的 run 的记录混进来时，`by_task` 会多出不在本 run
    作用域内的任务，TSR/pass^k 直接失真，且失败得很安静——这里显式抛错。
    """
    metas = [r for r in records if r.get("record_kind") == "run_meta"]
    if not metas:
        raise MetricInputError("缺少 run_meta，无法确定 run 作用域")
    allowed = {str(task_id) for task_id in (metas[0].get("task_ids") or [])}
    stray = sorted(
        {
            str(r.get("task_id"))
            for r in records
            if r.get("record_kind") == "reward" and str(r.get("task_id")) not in allowed
        }
    )
    if stray:
        raise MetricInputError(
            "reward 记录的任务不在 run_meta.task_ids 内："
            f"{stray}（run 作用域 {sorted(allowed)}）——拒绝出数"
        )


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="metrics", description="从 trace.jsonl 计算指标（M0-5b）")
    parser.add_argument("trace", type=Path)
    parser.add_argument("--json", action="store_true", help="输出完整 JSON")
    parser.add_argument("--k", type=int, nargs="+", default=[1, 3], help="pass^k 的 k 列表")
    args = parser.parse_args(argv)

    # 先过结构校验再出数：半截 trace（缺 run_end、hash 不符、断言条数不等）
    # 算出来的指标看起来完全正常，正是最危险的情形（M0-5b MINOR 3）。
    try:
        validate_trace(args.trace)
    except TraceValidationError as exc:
        print(exc.render(), file=sys.stderr)
        return 1

    records = load_records(args.trace)
    try:
        check_reward_task_scope(records)
    except MetricInputError as exc:
        print(f"E-SCOPE: {exc}", file=sys.stderr)
        return 1
    metrics = compute_metrics(records, k_values=args.k)
    if args.json:
        print(json.dumps(metrics, ensure_ascii=False, indent=2))
    else:
        print(format_report(metrics))
    return 0
