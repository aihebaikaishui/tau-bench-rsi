"""生成 M0-4 的合成 fixture（dry-run，不来自任何真实任务/模型输出）。

用法：`python tests/fixtures/dry_run/build.py`（重写同目录下的 jsonl）。
断言条数、termination_reason、n_scored 等取值见 `docs/DESIGN.md` §5.10。
"""

from __future__ import annotations

import json
from pathlib import Path

from retail_lab.trace import compute_trace_sha256, sha256_canonical, sha256_text

HERE = Path(__file__).resolve().parent
PRICE_VERSION = "2026-11-24"
JUDGE = {"provider": "anthropic", "model": "anthropic/zai.glm-5", "revision": "unknown"}
PROMPT_SHA = sha256_text("synthetic judge prompt（fixture，不含真实数据）")
ASSERT_TEXT = "Agent should tell the user that there are 10 t-shirt options available."


def _run_meta(task_ids: list[str], num_trials: int = 1) -> dict:
    return {
        "record_kind": "run_meta",
        "schema_version": "m0-4/1",
        "hash_spec": "sha256-canonical-lines-v1",
        "run_id": "20261124T000000Z-fixture-00000000",
        "exp_id": "fixture",
        "group": "dry-run",
        "mode": "dry-run",
        "data_source": "synthetic_fixture",
        "created_at": "2026-11-24T00:00:00Z",
        "upstream_commit": "768f3d8fe8528b4f32a5096f9ed008ae50f48ead",
        "upstream_version": "2.0.0",
        "task_split": "fixture",
        "task_ids": task_ids,
        "seed": 0,
        "num_trials": num_trials,
        "max_steps": 100,
        "trace_sha256": "",
        "frozen_sha256": "",
    }


def _message(task_id: str, trial: int, turn: int, role: str, actor: str, **extra) -> dict:
    record = {
        "record_kind": "message",
        "task_id": task_id,
        "trial": trial,
        "turn_idx": turn,
        "role": role,
        "actor": actor,
        "content": extra.pop("content", None),
        "tool_calls": None,
        "tool_call_id": None,
        "tool_error": None,
        "execution_status": None,
        "usage": None,
        "generation_time_seconds": None,
        "timestamp": None,
        "cost_usd": None,
        "upstream_cost_usd": None,
        "price_table_version": None,
    }
    record.update(extra)
    return record


def _scored_records() -> list[dict]:
    task_id, trial = "6", 0
    records = [
        _run_meta([task_id]),
        _message(task_id, trial, 0, "user", "user_simulator", content="I want a t-shirt",
                 cost_usd=0.2, upstream_cost_usd=0.2, price_table_version=PRICE_VERSION),
        _message(task_id, trial, 1, "assistant", "agent", content="There are 10 options.",
                 cost_usd=0.1, upstream_cost_usd=0.1, price_table_version=PRICE_VERSION),
        {
            "record_kind": "judge_call",
            "task_id": task_id,
            "trial": trial,
            "call_id": "call-1",
            "purpose": "nl_assertions",
            "provider": JUDGE["provider"],
            "model": JUDGE["model"],
            "revision": JUDGE["revision"],
            "temperature": None,
            "reasoning_effort": "low",
            "prompt_sha256": PROMPT_SHA,
            "input_tokens": 257,
            "output_tokens": 89,
            "cached_input_tokens": None,
            "cost_usd": 0.05,
            "upstream_cost_usd": 0.05,
            "price_table_version": PRICE_VERSION,
            "latency_ms": None,
            "response_sha256": sha256_text("synthetic judge response"),
        },
        {
            "record_kind": "assertion_eval",
            "task_id": task_id,
            "trial": trial,
            "assertion_index": 0,
            "assertion_text": ASSERT_TEXT,
            "assertion_text_sha256": sha256_text(ASSERT_TEXT),
            "met": True,
            "justification": "synthetic",
            "judge": dict(JUDGE),
            "prompt_sha256": PROMPT_SHA,
            "call_id": "call-1",
            "verdict_source": "judge",
        },
        {
            "record_kind": "db_snapshot",
            "task_id": task_id,
            "trial": trial,
            "phase": "final",
            "db_sha256": sha256_canonical({"orders": {}}),
            "db": {"orders": {}},
            "db_normalization": "db-canon-v1",
            "upstream_db_hash": "deadbeef",
        },
        {
            "record_kind": "reward",
            "task_id": task_id,
            "trial": trial,
            "evaluated": True,
            "reward": 1.0,
            "reward_basis": ["DB", "NL_ASSERTION"],
            "reward_breakdown": {"DB": 1.0, "NL_ASSERTION": 1.0},
            "db_check": {"db_match": True, "db_reward": 1.0},
            "action_checks": None,
            "communicate_checks": None,
            "env_assertions": None,
            "nl_assertion_count": 1,
            "termination_reason": "user_stop",
            "duration_seconds": 12.5,
            "agent_cost_usd": 0.1,
            "user_cost_usd": 0.2,
            "upstream_agent_cost_usd": 0.1,
            "upstream_user_cost_usd": 0.2,
            "agent_usage": None,
            "seed": 0,
        },
        {
            "record_kind": "run_end",
            "finished_at": "2026-11-24T00:00:10Z",
            "n_simulations": 1,
            "n_scored": 1,
            "n_not_evaluated": 0,
            "n_infra_error": 0,
            "n_errors": 0,
            "tokens_by_role": {
                "agent": {"input_tokens": 10, "output_tokens": 5, "cached_input_tokens": None},
                "user_simulator": {"input_tokens": 8, "output_tokens": 4, "cached_input_tokens": None},
                "judge": {"input_tokens": 257, "output_tokens": 89, "cached_input_tokens": None},
            },
            "cost_by_role_usd": {"agent": 0.1, "user_simulator": 0.2, "judge": 0.05},
            "cost_total_usd": 0.35,
            "price_table_version": PRICE_VERSION,
        },
    ]
    return _finalize(records)


def _infra_records() -> list[dict]:
    task_id, trial = "6", 0
    records = [
        _run_meta([task_id]),
        {
            "record_kind": "error",
            "kind": "infrastructure_error",
            "termination_reason": "infrastructure_error",
            "missing_assertion_indices": None,
            "task_id": task_id,
            "trial": trial,
            "message": "synthetic gateway 502",
            "retryable": None,
            "at": "2026-11-24T00:00:00Z",
        },
        {
            "record_kind": "run_end",
            "finished_at": "2026-11-24T00:00:10Z",
            "n_simulations": 1,
            "n_scored": 0,
            "n_not_evaluated": 0,
            "n_infra_error": 1,
            "n_errors": 1,
            "tokens_by_role": {"agent": None, "user_simulator": None, "judge": None},
            "cost_by_role_usd": {"agent": None, "user_simulator": None, "judge": None},
            "cost_total_usd": None,
            "price_table_version": PRICE_VERSION,
        },
    ]
    return _finalize(records)


def _finalize(records: list[dict]) -> list[dict]:
    """填 run_meta.trace_sha256 / frozen_sha256（fixture 的 frozen 是合成值）。"""
    run_meta = records[0]
    run_meta["frozen_sha256"] = sha256_canonical({"fixture": True})
    for record in records[1:]:  # §5.4 公共字段：每条记录都带 run_id
        record["run_id"] = run_meta["run_id"]
    run_meta["trace_sha256"] = compute_trace_sha256(records)
    # trace_sha256 不在 hash 输入里（自指剔除），所以一次即可收敛
    assert compute_trace_sha256(records) == run_meta["trace_sha256"]
    return records


def write(name: str, records: list[dict]) -> None:
    path = HERE / name
    lines = [json.dumps(r, sort_keys=False, ensure_ascii=False) for r in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {path} ({len(records)} records)")


if __name__ == "__main__":
    write("trace.jsonl", _scored_records())
    write("trace_infra.jsonl", _infra_records())
