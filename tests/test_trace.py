"""M0-4 `validate_trace` 的验收测试（`docs/DESIGN.md` §5.9 / §5.10）。

覆盖：正例 A（scored）、正例 B（infra-error）、反例 1–4（缺 assertion_index、
V8 例外、V11 互斥、V8 范围），以及 V1/V2/V4/V6/V9/V10/V12/V13 的最小反例。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from retail_lab import trace

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "dry_run"


def _load(name: str = "trace.jsonl") -> list[dict]:
    return trace.load_trace(FIXTURES / name)


def _rehash(records: list[dict]) -> list[dict]:
    """改动记录后重算 trace_sha256，避免 E-V2 抢在其他规则前面报错。"""
    records[0]["trace_sha256"] = trace.compute_trace_sha256(records)
    return records


def _by_kind(records: list[dict], kind: str) -> list[dict]:
    return [r for r in records if r.get("record_kind") == kind]


def _code(records: list[dict], frozen: dict | None = None) -> str:
    with pytest.raises(trace.TraceValidationError) as excinfo:
        trace.validate_records(records, frozen)
    return excinfo.value.code


# --------------------------------------------------------------------------- #
# 正例
# --------------------------------------------------------------------------- #


def test_positive_scored_trace_passes():
    """正例 A：scored trial（2 message + judge_call + assertion_eval + db + reward）。"""
    summary = trace.validate_records(_load("trace.jsonl"))
    assert summary["n_records"] == 8
    assert summary["n_simulations"] == 1


def test_positive_infra_trace_passes():
    """正例 B（评审 MAJOR-2）：只有 error(infrastructure_error)、无 reward。"""
    records = _load("trace_infra.jsonl")
    summary = trace.validate_records(records)
    assert summary["n_records"] == 3
    assert _by_kind(records, "reward") == []
    assert records[-1]["n_scored"] == 0
    assert records[-1]["n_infra_error"] == 1


def test_positive_judge_error_trace_passes():
    """M1-10 复核 18 MAJOR-1：judge_error 是独立类别，不算 infra，也不判 PASS。"""
    records = _load("trace_infra.jsonl")
    error = _by_kind(records, "error")[0]
    error["kind"] = "judge_error"
    error["termination_reason"] = "judge_json_invalid"
    end = records[-1]
    end["n_infra_error"] = 0
    end["n_not_evaluated"] = 1
    end["n_judge_errors"] = 1
    end["n_judge_retries"] = 0
    end["n_judge_calls"] = 0
    summary = trace.validate_records(_rehash(records))
    assert summary["n_records"] == 3


def test_negative_judge_error_and_infra_same_trial():
    """judge_error 与 infrastructure_error 不能同时覆盖同一 cell。"""
    records = _load("trace_infra.jsonl")
    records.insert(
        len(records) - 1,
        {
            "record_kind": "error",
            "run_id": records[0]["run_id"],
            "kind": "judge_error",
            "termination_reason": "judge_json_invalid",
            "missing_assertion_indices": None,
            "task_id": "6",
            "trial": 0,
            "message": "judge JSON 解析失败",
            "retryable": None,
            "at": "2026-11-24T00:00:05Z",
        },
    )
    assert _code(_rehash(records)) == "E-V11"


def test_cli_exit_zero_and_prints_ok():
    proc = subprocess.run(
        [sys.executable, "-m", "retail_lab.trace", str(FIXTURES / "trace.jsonl")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.startswith("OK: 1 run, 8 records")


# --------------------------------------------------------------------------- #
# 反例 1–4（§5.10 指定）
# --------------------------------------------------------------------------- #


def test_negative_missing_assertion_index_reports_v3_not_v5():
    """反例 1 + V3′ 优先级：缺 assertion_index 一律 E-V3，不让 V5 抢。"""
    records = _load()
    del _by_kind(records, "assertion_eval")[0]["assertion_index"]
    assert _code(_rehash(records)) == "E-V3"


def test_v8_allows_missing_assertions_listed_in_error():
    """反例 2：n(assertion_eval)=1、nl=2 且 missing=[1] 必须通过。"""
    records = _load()
    records[0]["task_ids"] = ["6"]
    assertion = _by_kind(records, "assertion_eval")[0]
    assertion["assertion_index"] = 0
    reward = _by_kind(records, "reward")[0]
    reward["nl_assertion_count"] = 2
    run_end_index = len(records) - 1
    records.insert(
        run_end_index,
        {
            "record_kind": "error",
            "run_id": records[0]["run_id"],
            "kind": "judge_missing_assertion",
            "termination_reason": None,
            "missing_assertion_indices": [1],
            "task_id": "6",
            "trial": 0,
            "message": "judge 少回了一条断言",
            "retryable": None,
            "at": "2026-11-24T00:00:05Z",
        },
    )
    records[-1]["n_errors"] = 1
    trace.validate_records(_rehash(records))

    # 同一条缺失记录去掉 → E-V8
    dropped = _load()
    dropped[0]["task_ids"] = ["6"]
    _by_kind(dropped, "reward")[0]["nl_assertion_count"] = 2
    assert _code(_rehash(dropped)) == "E-V8"


def test_negative_reward_and_infra_same_trial():
    """反例 3：同一 (task, trial) 同时有 reward 与 infrastructure_error → E-V11。"""
    records = _load()
    records.insert(
        len(records) - 1,
        {
            "record_kind": "error",
            "run_id": records[0]["run_id"],
            "kind": "infrastructure_error",
            "termination_reason": "infrastructure_error",
            "missing_assertion_indices": None,
            "task_id": "6",
            "trial": 0,
            "message": "dup",
            "retryable": None,
            "at": "2026-11-24T00:00:05Z",
        },
    )
    assert _code(_rehash(records)) == "E-V11"


def test_v8_scope_excludes_not_evaluated_trial():
    """反例 4：evaluated=false 的 trial 有断言但不跑 V8（由 V11 管）。"""
    records = _load()
    reward = _by_kind(records, "reward")[0]
    reward["evaluated"] = False
    reward["termination_reason"] = "max_steps"
    reward["reward"] = 0.0
    reward["reward_basis"] = None
    # 删掉断言记录：若 V8 范围写错，会在这里报错
    records = [r for r in records if r.get("record_kind") != "assertion_eval"]
    records = [r for r in records if r.get("record_kind") != "judge_call"]
    records[-1]["n_not_evaluated"] = 1
    trace.validate_records(_rehash(records))


# --------------------------------------------------------------------------- #
# 其他规则的最小反例
# --------------------------------------------------------------------------- #


def test_v1_requires_run_meta_first_and_run_end_last():
    records = _load()
    records.insert(0, records[0])
    assert _code(records) == "E-V1"


def test_v2_detects_tampered_record():
    records = _load()
    _by_kind(records, "message")[0]["content"] = "tampered"
    assert _code(records) == "E-V2"


def test_v2_checks_frozen_trace_sha256(tmp_path):
    records = _load()
    frozen = {"frozen": {"pricing": {"version": "2026-11-24"}}, "finish": {"trace_sha256": "0" * 64}}
    frozen["frozen_sha256"] = trace.compute_frozen_sha256(frozen["frozen"])
    assert _code(records, frozen) == "E-V2"


def test_v4_rejects_non_contiguous_turns():
    records = _load()
    _by_kind(records, "message")[1]["turn_idx"] = 5
    assert _code(_rehash(records)) == "E-V4"


def test_v4_rejects_duplicate_turn():
    records = _load()
    _by_kind(records, "message")[1]["turn_idx"] = 0
    assert _code(_rehash(records)) == "E-V4"


def test_v6_rejects_unknown_call_id():
    records = _load()
    _by_kind(records, "assertion_eval")[0]["call_id"] = "call-x"
    assert _code(_rehash(records)) == "E-V6"


def test_v6_rejects_judge_triple_mismatch():
    records = _load()
    _by_kind(records, "assertion_eval")[0]["judge"]["revision"] = "v9"
    assert _code(_rehash(records)) == "E-V6"


def test_v9_requires_price_table_version():
    records = _load()
    _by_kind(records, "message")[0]["price_table_version"] = None
    assert _code(_rehash(records)) == "E-V9"


def test_v10_dry_run_must_be_synthetic_fixture():
    records = _load()
    records[0]["data_source"] = "upstream"
    assert _code(_rehash(records)) == "E-V10"


def test_v11_counts_must_match_records():
    records = _load()
    records[-1]["n_scored"] = 2
    assert _code(_rehash(records)) == "E-V11"


def test_v12_rejects_dangling_tool_result():
    records = _load()
    records.insert(
        len(records) - 1,
        {
            "record_kind": "message",
            "run_id": records[0]["run_id"],
            "task_id": "6",
            "trial": 0,
            "turn_idx": 2,
            "role": "tool",
            "actor": "environment",
            "content": "ok",
            "tool_calls": None,
            "tool_call_id": "call-not-declared",
            "tool_error": False,
            "execution_status": "executed",
            "usage": None,
            "generation_time_seconds": None,
            "timestamp": None,
            "cost_usd": None,
            "upstream_cost_usd": None,
            "price_table_version": None,
        },
    )
    assert _code(_rehash(records)) == "E-V12"


def test_v13_rejects_cost_mismatch():
    records = _load()
    _by_kind(records, "reward")[0]["agent_cost_usd"] = 0.9
    assert _code(_rehash(records)) == "E-V13"


def test_v13_rejects_total_when_role_missing():
    records = _load()
    records[-1]["cost_by_role_usd"]["judge"] = None
    assert _code(_rehash(records)) == "E-V13"


def test_v3_rejects_wrong_type_and_unknown_kind():
    records = _load()
    records[0]["num_trials"] = "1"
    assert _code(_rehash(records)) == "E-V3"

    records = _load()
    records[0]["record_kind"] = "run_meta_typo"
    assert _code(records) == "E-V3"


def test_hash_is_line_order_sensitive():
    """§5.3 第 2 步：行序不重排 → 交换两条记录顺序 hash 必须不同。"""
    records = _load()
    swapped = list(records)
    swapped[1], swapped[2] = swapped[2], swapped[1]
    assert trace.compute_trace_sha256(records) != trace.compute_trace_sha256(swapped)


def test_hash_excludes_trace_sha256_key_recursively():
    records = _load()
    before = trace.compute_trace_sha256(records)
    records[0]["trace_sha256"] = "0" * 64
    assert trace.compute_trace_sha256(records) == before
    records[0]["trace_sha256"] = "1" * 64
    assert trace.compute_trace_sha256(records) == before


def test_cli_reports_error_code_and_exits_nonzero(tmp_path):
    records = _load()
    del _by_kind(records, "assertion_eval")[0]["assertion_index"]
    path = tmp_path / "broken.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in _rehash(records)) + "\n", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "-m", "retail_lab.trace", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    # tau2 导入日志也走 stderr，只断言最后一行是我们的错误码
    assert proc.stderr.strip().splitlines()[-1].startswith("E-V3:")


# --------------------------------------------------------------------------- #
# 评审 MAJOR（2026-11-24 复核）：V11 必须是集合语义，不能只比总数
# --------------------------------------------------------------------------- #


def test_v11_rejects_task_id_outside_run_meta():
    """把任务级记录的 task_id 改成 999（总数不变）必须报 E-V11。"""
    records = _load()
    for record in records[1:-1]:
        if "task_id" in record:
            record["task_id"] = "999"
    _rehash(records)
    assert _code(records) == "E-V11"


def test_v11_rejects_missing_trial():
    """num_trials=2 但只给了 trial 0 的记录：总数不足，集合也不足。"""
    records = _load()
    records[0]["num_trials"] = 2
    _rehash(records)
    assert _code(records) == "E-V11"


def test_v11_rejects_extra_key_swapped_for_missing():
    """丢一题换一题（总数不变，集合不同）必须报 E-V11。"""
    records = _load()
    records[0]["task_ids"] = ["6", "7"]
    records[0]["num_trials"] = 1
    records[-1]["n_simulations"] = 2
    _rehash(records)
    assert _code(records) == "E-V11"


def test_v11_rejects_two_trials_same_key():
    """同一 (task_id, trial) 出两条 reward 必须报 E-V11。"""
    records = _load()
    reward = _by_kind(records, "reward")[0]
    duplicate = dict(reward)
    records.insert(len(records) - 1, duplicate)
    records[-1]["n_scored"] = 2
    records[-1]["n_simulations"] = 2
    records[0]["num_trials"] = 2
    _rehash(records)
    # trial 仍是 0，缺 trial 1 → 集合报错（无论缺/多，都是 E-V11）
    assert _code(records) == "E-V11"


# --------------------------------------------------------------------------- #
# 评审 MINOR：字段表与枚举
# --------------------------------------------------------------------------- #


def test_run_end_requires_price_table_version():
    records = _load()
    del records[-1]["price_table_version"]
    _rehash(records)
    assert _code(records) == "E-V3"


def test_enum_rejects_bad_message_role():
    records = _load()
    message = _by_kind(records, "message")[0]
    message["role"] = "assistent"
    _rehash(records)
    assert _code(records) == "E-V3"


def test_enum_rejects_bad_error_kind():
    records = _load("trace_infra.jsonl")
    _by_kind(records, "error")[0]["kind"] = "infra_error"
    _rehash(records)
    assert _code(records) == "E-V3"


def test_enum_rejects_bad_group():
    records = _load()
    records[0]["group"] = "X"
    _rehash(records)
    assert _code(records) == "E-V3"


def test_enum_accepts_milestone_group_notation():
    """`docs/EXPERIMENTS.md` 的 M1-1 命令用 `--group M1`，里程碑写法必须过校验。"""
    records = _load()
    for value in ("M1", "M2", "M3", "M4", "A"):
        records[0]["group"] = value
        _rehash(records)
        trace.validate_records(records)  # 不抛即通过


def test_enum_rejects_bad_verdict_source():
    records = _load()
    _by_kind(records, "assertion_eval")[0]["verdict_source"] = "guessed"
    _rehash(records)
    assert _code(records) == "E-V3"


def test_v14_rejects_judge_call_without_sampling_params():
    records = _load()
    call = _by_kind(records, "judge_call")[0]
    call["temperature"] = None
    call["reasoning_effort"] = None
    _rehash(records)
    assert _code(records) == "E-V14"


def test_v14_allows_reasoning_effort_only():
    records = _load()
    call = _by_kind(records, "judge_call")[0]
    assert call["temperature"] is None
    assert call["reasoning_effort"] == "low"
    trace.validate_records(records)  # 不抛


def test_verdicts_sha256_ignores_justification_and_order():
    base = [
        {
            "record_kind": "assertion_eval",
            "task_id": "8",
            "trial": 1,
            "assertion_index": 0,
            "assertion_text_sha256": "a1",
            "met": True,
            "verdict_source": "judge",
            "prompt_sha256": "p1",
            "judge": {"provider": "anthropic", "model": "m", "revision": "unknown"},
            "justification": "第一种措辞",
        },
        {
            "record_kind": "assertion_eval",
            "task_id": "3",
            "trial": 0,
            "assertion_index": 1,
            "assertion_text_sha256": "a2",
            "met": False,
            "verdict_source": "judge",
            "prompt_sha256": "p2",
            "judge": {"provider": "anthropic", "model": "m", "revision": "unknown"},
            "justification": "理由",
        },
    ]
    from retail_lab.trace import verdicts_sha256

    first = verdicts_sha256(base)
    shuffled = base[::-1]
    different_justification = [dict(r, justification="换一种说法") for r in base]
    flipped = [dict(base[0], met=False), base[1]]

    assert verdicts_sha256(shuffled) == first
    assert verdicts_sha256(different_justification) == first
    assert verdicts_sha256(flipped) != first
    assert verdicts_sha256([{"record_kind": "message"}]) == verdicts_sha256([])
