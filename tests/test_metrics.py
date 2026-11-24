"""M0-5b：`retail_lab.metrics` 的单测。

三条构造样本对应验收项③（3 条构造样本判定正确）：
- `sample_mixed`：3 任务 × 2 trials，含 1 条 infra error 与 1 条真失败 → 验 TSR macro、
  pass^2、infra 剔除、pooled 与 macro 的差异（证明不是 pooled）。
- `sample_all_infra`：某任务两条都被剔 → `excluded_tasks`，该任务不进 TSR 分母、不记 0。
- `sample_no_k`：trial 数不足 k → pass^k 记 N/A 且不崩；成本/token 缺失一律 null，
  未测 judge 指标必须出现在 `unmeasured` 里。

另有一条与官方公式对拍（用官方 `pass_hat_k(n, s, 1)` 手算），确保判定逻辑没有二次实现。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tau2.metrics.agent_metrics import pass_hat_k

from retail_lab import metrics as metrics_mod
from retail_lab import trace as trace_mod
from retail_lab.metrics import (
    UNMEASURED_JUDGE_METRICS,
    check_reward_task_scope,
    compute_metrics,
    format_report,
    percentile,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "dry_run"


def _run_meta(task_ids: list[str], num_trials: int = 1) -> dict:
    return {
        "record_kind": "run_meta",
        "run_id": "20260101T000000Z-test-0000",
        "exp_id": "test",
        "group": "calibration",
        "mode": "experiment",
        "task_split": "smoke",
        "data_source": "upstream",
        "task_ids": task_ids,
        "num_trials": num_trials,
        "trace_sha256": "0" * 64,
    }


def _reward(task_id: str, trial: int, reward: float, **extra) -> dict:
    record = {
        "record_kind": "reward",
        "task_id": task_id,
        "trial": trial,
        "evaluated": True,
        "reward": reward,
        "reward_basis": ["RewardType.DB"],
        "reward_breakdown": {"DB": reward, "NL_ASSERTION": None, "COMMUNICATE": None},
        "run_id": "20260101T000000Z-test-0000",
    }
    record.update(extra)
    return record


def _infra(task_id: str, trial: int) -> dict:
    return {
        "record_kind": "error",
        "task_id": task_id,
        "trial": trial,
        "kind": "infrastructure_error",
        "termination_reason": "infrastructure_error",
        "detail": "gateway 502",
        "run_id": "20260101T000000Z-test-0000",
    }


def _message(task_id: str, trial: int, idx: int, **extra) -> dict:
    record = {
        "record_kind": "message",
        "task_id": task_id,
        "trial": trial,
        "turn_idx": idx,
        "role": "assistant",
        "actor": "agent",
        "content": "hi",
        "tool_calls": None,
        "tool_call_id": None,
        "tool_error": None,
        "execution_status": None,
        "usage": None,
        "usage_raw": None,
        "generation_time_seconds": None,
        "timestamp": f"2026-01-01T00:00:{idx:02d}",
        "cost_usd": None,
        "upstream_cost_usd": None,
        "price_table_version": None,
        "run_id": "20260101T000000Z-test-0000",
    }
    record.update(extra)
    return record


# --------------------------------------------------------------------------- #


def sample_mixed() -> list[dict]:
    """任务 a：2/2 成功；b：1/2；c：1 真失败 + 1 infra（被剔）。"""
    records: list[dict] = [_run_meta(["a", "b", "c"], num_trials=2)]
    records += [_reward("a", 0, 1.0), _reward("a", 1, 1.0)]
    records += [_reward("b", 0, 1.0), _reward("b", 1, 0.0)]
    records += [_reward("c", 0, 0.0), _infra("c", 1)]
    return records


def sample_all_infra() -> list[dict]:
    records: list[dict] = [_run_meta(["a", "b"], num_trials=2)]
    records += [_reward("a", 0, 1.0), _reward("a", 1, 0.0)]
    records += [_infra("b", 0), _infra("b", 1)]
    return records


def sample_no_k() -> list[dict]:
    records: list[dict] = [_run_meta(["a"], num_trials=1)]
    records += [_reward("a", 0, 1.0)]
    records += [
        _message("a", 0, 0, tool_calls=[{"name": "get_user_details"}], cost_usd=0.001),
        _message(
            "a",
            0,
            1,
            role="tool",
            actor="environment",
            execution_status="rejected",
            tool_error="user said no",
        ),
        _message(
            "a",
            0,
            2,
            role="tool",
            actor="environment",
            execution_status="executed",
            tool_error="boom",
        ),
        _message(
            "a",
            0,
            3,
            role="tool",
            actor="environment",
            execution_status="executed",
            tool_error=None,
        ),
    ]
    return records


# --------------------------------------------------------------------------- #
# 样本 1：TSR 是任务 macro，不是 pooled
# --------------------------------------------------------------------------- #


def test_mixed_tsr_is_task_macro_not_pooled():
    metrics = compute_metrics(sample_mixed(), k_values=(1,))
    # a=1.0, b=0.5, c=0/1=0.0 → macro = 0.5
    assert metrics["tsr"] == pytest.approx(0.5)
    # pooled = (2+1+0)/5 = 0.6，刻意不同于 macro，用来证明口径没走错
    assert metrics["pooled_success_rate"] == pytest.approx(0.6)
    assert metrics["n_valid_trials"] == 5
    assert metrics["n_infra_error_trials"] == 1


def test_mixed_matches_official_pass_hat_formula():
    """对拍官方公式：TSR == mean(pass_hat_k(n_trials, success, 1))。"""
    metrics = compute_metrics(sample_mixed(), k_values=(1,))
    official = [
        pass_hat_k(2, 2, 1),  # a
        pass_hat_k(2, 1, 1),  # b
        pass_hat_k(1, 0, 1),  # c（1 条 infra 被剔后只剩 1 条真失败）
    ]
    assert metrics["tsr"] == pytest.approx(sum(official) / len(official))
    assert metrics["per_task"]["c"]["n_trials"] == 1
    assert metrics["per_task"]["c"]["pass_hat_1"] == pytest.approx(0.0)


def test_mixed_pass_hat_2_is_na_when_any_task_has_fewer_trials():
    metrics = compute_metrics(sample_mixed(), k_values=(1, 2))
    # 官方 get_metrics_df 取 max_k = min(各任务 trials)=1，故 k=2 整体 N/A；
    # 单看 a 的公式：C(2,2)/C(2,2)=1；c 只有 1 trial 不能算，也不许补 0。
    assert isinstance(metrics["pass_hat_k"]["pass^2"], str)
    assert metrics["pass_hat_k"]["pass^2"].startswith("N/A")
    assert metrics["per_task"]["c"]["pass_hat_2"] is None
    assert metrics["per_task"]["a"]["pass_hat_2"] == pytest.approx(1.0)


def test_infra_error_is_excluded_from_denominator():
    metrics = compute_metrics(sample_mixed(), k_values=(1,))
    assert metrics["excluded_tasks"] == []
    assert metrics["per_task"]["c"]["n_trials"] == 1
    # 若把 infra 当真失败算进分母，c 会是 0/2=0，TSR 变成 0.4167
    assert metrics["tsr"] > 0.4167


# --------------------------------------------------------------------------- #
# 样本 2：全被剔的任务记 excluded，不记 0
# --------------------------------------------------------------------------- #


def test_all_infra_task_is_excluded_not_zero():
    metrics = compute_metrics(sample_all_infra(), k_values=(1,))
    assert metrics["excluded_tasks"] == ["b"]
    assert metrics["per_task"]["b"]["n_trials"] == 0
    assert metrics["per_task"]["b"]["pass_hat_1"] is None
    # 任务 a 的 2 个 trial 一成一败 → pass_hat_1 = 0.5，且它是 macro 里唯一的任务；
    # 任务 b 全被 infra 剔除、不进 macro。若把 b 当失败补一个 0 进 macro，就会变成 0.25
    assert metrics["tsr"] == pytest.approx(0.5)
    assert metrics["n_infra_error_trials"] == 2


def test_reward_outside_run_task_ids_is_rejected():
    """M0-5b MINOR 4：reward 落在 run_meta.task_ids 之外必须显式报错，不能悄悄出数。"""
    records = sample_mixed() + [_reward("z", 0, 1.0)]
    with pytest.raises(metrics_mod.MetricInputError) as exc:
        metrics_mod.check_reward_task_scope(records)
    assert "z" in str(exc.value) and "拒绝出数" in str(exc.value)

    # 本 run 内的 reward 一律通过（不误伤）
    metrics_mod.check_reward_task_scope(sample_mixed())


def test_metrics_entry_validates_trace_first(tmp_path, capsys):
    """M0-5b MINOR 3：入口先 validate_trace，坏 trace 直接 rc=1、不出指标。"""
    broken = tmp_path / "trace.jsonl"
    broken.write_text('{"record_kind": "run_meta"}\n', encoding="utf-8")
    rc = metrics_mod.main([str(broken)])
    assert rc == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("E-")
    assert "TSR" not in captured.out


# --------------------------------------------------------------------------- #
# 样本 3：k 不足记 N/A、成本缺失记 null、工具执行单列、未测指标不留空
# --------------------------------------------------------------------------- #


def test_no_k_trials_reports_na_instead_of_raising():
    metrics = compute_metrics(sample_no_k(), k_values=(1, 3))
    assert metrics["pass_hat_k"]["pass^1"] == pytest.approx(1.0)
    assert isinstance(metrics["pass_hat_k"]["pass^3"], str)
    assert metrics["pass_hat_k"]["pass^3"].startswith("N/A")
    assert metrics["pass_hat_k"]["pass^3"] != 0.0


def test_cost_missing_is_null_not_zero():
    records = sample_no_k() + [_reward("a", 0, 1.0)]
    metrics = compute_metrics(records, k_values=(1,))
    # message 只给了一条 agent 成本 0.001；user 没有 → null
    assert metrics["cost_by_role_usd"]["agent"] == pytest.approx(0.001)
    assert metrics["cost_by_role_usd"]["user_simulator"] is None
    # judge **0 次调用且 0 条断言评估** ⇒ 成本 0.0（确实没花），tokens 仍 null（M-3）
    assert metrics["cost_by_role_usd"]["judge"] == pytest.approx(0.0)
    assert metrics["tokens_by_role"]["judge"] is None
    # 但 user 角色缺数据 → 总价与单价仍一律 null，不补 0
    assert metrics["cost_total_usd"] is None
    assert metrics["cost_per_scored_trial_usd"] is None


def test_tool_execution_separates_rejected_from_failure():
    metrics = compute_metrics(sample_no_k(), k_values=(1,))
    tool = metrics["tool_execution"]
    assert tool["executed"] == 2
    assert tool["executed_ok"] == 1
    assert tool["executed_error"] == 1
    assert tool["rejected"] == 1  # 拒绝单列，不混进失败率
    assert tool["success_rate"] == pytest.approx(0.5)


def test_unmeasured_judge_metrics_are_explicit():
    metrics = compute_metrics(sample_no_k(), k_values=(1, 3))
    assert metrics["unmeasured"] == UNMEASURED_JUDGE_METRICS
    assert "tool_semantic_accuracy" in metrics["unmeasured"]
    assert all(reason.startswith("需") for reason in metrics["unmeasured"].values())
    report = format_report(metrics)
    assert "未测" in report
    assert "trials<k 不报" in report  # pass^k 的 N/A 说明（M-1 文案）出现在报告里


def test_success_rate_zero_successes_is_na():
    records = [_run_meta(["a"], num_trials=1), _reward("a", 0, 0.0)]
    metrics = compute_metrics(records, k_values=(1,))
    assert metrics["cost_per_success_usd"] == "N/A（successes=0）"
    assert metrics["tsr"] == pytest.approx(0.0)


# --------------------------------------------------------------------------- #
# 百分位：线性插值
# --------------------------------------------------------------------------- #


def test_percentile_linear_interpolation():
    values = [1, 2, 3, 4]
    assert percentile(values, 50) == pytest.approx(2.5)
    assert percentile(values, 90) == pytest.approx(3.7)
    assert percentile([], 50) is None
    assert percentile([7], 90) == pytest.approx(7.0)


def test_latency_wall_uses_first_last_timestamps():
    records = [_run_meta(["a"], num_trials=1), _reward("a", 0, 1.0)]
    records += [
        _message("a", 0, 0, timestamp="2026-01-01T00:00:00"),
        _message("a", 0, 1, timestamp="2026-01-01T00:00:10"),
        _message("a", 0, 2, timestamp="2026-01-01T00:00:30"),
    ]
    metrics = compute_metrics(records, k_values=(1,))
    assert metrics["latency_s"]["wall_s"]["p50"] == pytest.approx(30.0)
    assert metrics["latency_s"]["n"] == 1


def test_missing_run_meta_raises():
    with pytest.raises(ValueError, match="run_meta"):
        compute_metrics([_reward("a", 0, 1.0)])


def test_judge_zero_calls_cost_is_zero_total_still_sums():
    """M-3：judge 0 调用 ⇒ judge=0.0，总价 = agent+user（不再被 null 带崩）。"""
    records = [_run_meta(["a"], num_trials=1), _reward("a", 0, 1.0)]
    records += [
        _message("a", 0, 0, actor="agent", cost_usd=0.002),
        _message("a", 0, 1, actor="user_simulator", role="user", cost_usd=0.001),
    ]
    metrics = compute_metrics(records, k_values=(1,))
    assert metrics["judge_calls"] == 0
    assert metrics["assertion_evals"] == 0
    assert metrics["cost_by_role_usd"]["judge"] == pytest.approx(0.0)
    assert metrics["cost_total_usd"] == pytest.approx(0.003)
    assert metrics["cost_per_scored_trial_usd"] == pytest.approx(0.003)


def test_assertion_evals_without_judge_call_keeps_cost_null():
    """有断言评估却没有调用记录 ⇒ 数据缺失，成本必须 null（不能当 0）。"""
    records = [_run_meta(["a"], num_trials=1), _reward("a", 0, 1.0)]
    records += [
        _message("a", 0, 0, actor="agent", cost_usd=0.002),
        _message("a", 0, 1, actor="user_simulator", role="user", cost_usd=0.001),
        {
            "record_kind": "assertion_eval",
            "task_id": "a",
            "trial": 0,
            "assertion_index": 0,
            "assertion_text_sha256": "0" * 64,
            "met": True,
            "verdict_source": "judge",
            "prompt_sha256": "0" * 64,
            "run_id": "20260101T000000Z-test-0000",
        },
    ]
    metrics = compute_metrics(records, k_values=(1,))
    assert metrics["cost_by_role_usd"]["judge"] is None
    assert metrics["cost_total_usd"] is None


# --------------------------------------------------------------------------- #
# CLI 入口（M0-5b 复审 MINOR 3/4）：先 validate_trace 再出数；作用域外 task 拒算
# --------------------------------------------------------------------------- #


def test_cli_rejects_invalid_trace_before_computing(tmp_path, capsys):
    """缺 run_end 的 trace 必须被 validate_trace 拦下，而不是算出一份看似正常的指标。"""
    lines = (FIXTURES / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    broken = tmp_path / "trace.jsonl"
    broken.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")

    code = metrics_mod.main([str(broken)])
    captured = capsys.readouterr()

    assert code == 1
    assert captured.out == ""
    assert "E-V" in captured.err


def test_cli_rejects_reward_task_outside_run_scope(tmp_path, capsys):
    """reward 的 task_id 不在 run_meta.task_ids 内 ⇒ 拒绝出数（结构校验先拦，V8/V11）。"""
    records = trace_mod.load_trace(FIXTURES / "trace.jsonl")
    for record in records:
        if record.get("record_kind") == "reward":
            record["task_id"] = "999"
    records[0]["trace_sha256"] = trace_mod.compute_trace_sha256(records)
    path = tmp_path / "trace.jsonl"
    path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False) for record in records) + "\n",
        encoding="utf-8",
    )

    assert metrics_mod.main([str(path)]) == 1
    err = capsys.readouterr().err
    assert "E-V" in err
    assert "999" in err


def test_check_reward_task_scope_rejects_unknown_task():
    """直接调用 compute_metrics 的入口也要拦住作用域外的任务（V11 之外的二次防线）。"""
    records = [_run_meta(["a"]), _reward("b", 0, 1.0)]
    with pytest.raises(metrics_mod.MetricInputError, match="不在 run_meta.task_ids"):
        check_reward_task_scope(records)


def test_check_reward_task_scope_accepts_in_scope_task():
    records = [_run_meta(["a"]), _reward("a", 0, 1.0)]
    check_reward_task_scope(records)  # 不抛即通过
