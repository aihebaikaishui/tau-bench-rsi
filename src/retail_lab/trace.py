"""M0-4 trace schema 与校验（`validate_trace`）。

规范来源：`docs/DESIGN.md` §5.3（run 级 `trace_sha256`）、§5.4（八种 record_kind）、
§5.5（逐字段表）、§5.6（frozen.json 两阶段）、§5.7（Tier② 缓存键）、
§5.8（缺失值语义）、§5.9（V1–V13）。

设计取舍：
- 记录是**纯 dict**，不自造 ORM/dataclass：trace 是交换格式，M1-3 还要直接
  从记录的 7 个字段拼缓存键，多一层模型只会让「原样保留上游值」更难保证。
- 校验失败一律抛 `TraceValidationError(code=..., path=...)`，CLI 打印
  `<CODE>: <path> <detail>` 并非零退出；CODE 与 `docs/DESIGN.md` §5.9 对齐。
- `null` 是**合法值**（§5.8：未采集/不适用一律 null），所以类型检查区分
  「必填但可为 null」与「必填且非 null」。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Iterator

SCHEMA_VERSION = "m0-4/1"
TRACE_V2_SCHEMA_VERSION = "m1-7/2"
RECORD_HASH_SPEC = "sha256-canonical-record-v1"
V2_RECORD_KINDS = (
    "model_call",
    "context",
    "tool_event",
    "environment",
    "verification",
    "correction",
    "evaluation",
)
DIMENSIONS = tuple(f"D{i}" for i in range(1, 10))
VERDICTS = frozenset({"PASS", "FAIL", "UNKNOWN", "N/A"})
CASE_LABELS = frozenset({"Good", "Bad", "Improvable", "Uncertain"})
FORBIDDEN_REASONING_KEYS = frozenset(
    {"reasoning", "reasoning_text", "thinking", "chain_of_thought", "scratchpad"}
)
HASH_SPEC = "sha256-canonical-lines-v1"
RECORD_KINDS = (
    "run_meta",
    "message",
    "judge_call",
    "assertion_eval",
    "db_snapshot",
    "reward",
    "error",
    "run_end",
)
EVALUATED_TERMINATIONS = frozenset({"agent_stop", "user_stop"})


class TraceValidationError(Exception):
    """单条规则的违反。`code` 形如 `E-V3`，`path` 是字段路径或记录定位。"""

    def __init__(self, code: str, path: str, detail: str) -> None:
        self.code = code
        self.path = path
        self.detail = detail
        super().__init__(f"{code}: {path} {detail}".rstrip())

    def render(self) -> str:
        return f"{self.code}: {self.path} {self.detail}".rstrip()


# --------------------------------------------------------------------------- #
# canonical JSON / hash
# --------------------------------------------------------------------------- #


def canonical_json(obj: Any) -> str:
    """键排序、无多余空格的 UTF-8 JSON 文本（§5.3 第 1 步）。"""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_canonical(obj: Any) -> str:
    return sha256_text(canonical_json(obj))


def _strip_trace_sha256(obj: Any) -> Any:
    """递归剔除 `trace_sha256` 键（§5.3：避免自指）。"""
    if isinstance(obj, dict):
        return {
            k: _strip_trace_sha256(v)
            for k, v in obj.items()
            if k != "trace_sha256"
        }
    if isinstance(obj, list):
        return [_strip_trace_sha256(v) for v in obj]
    return obj


def compute_trace_sha256(records: Iterable[dict]) -> str:
    """run 级 hash：记录按**文件行序**，每行一条 canonical JSON，`\\n` 连接，末尾不加。

    行序不重排（§5.3 第 2 步）——重排会让「同一批记录换行序」判成同一 run。
    """
    lines = []
    for record in records:
        lines.append(canonical_json(_strip_trace_sha256(record)))
    return sha256_text("\n".join(lines))


def verdicts_sha256(records: Iterable[dict]) -> str:
    """判定内容索引 hash（ADR-0014），用于「同一 judge 口径 0 差异」比对。

    只取判定事实：task_id / trial / assertion_index / assertion_text_sha256 /
    met / verdict_source / prompt_sha256 / judge 三元组；**排除** justification
    （自由文本，措辞不同不代表判定不同）与 call_id/run_id（编号/批次不同不代表
    判定不同）。排序 (task_id 数值, trial, assertion_index)，每行 canonical JSON，
    `\n` 连接后末尾补一个 `\n`（行序稳定，便于逐行复算）。

    注意：这与 `frozen.finish.verdicts_sha256`（缓存 verdict 文件身份）不是同一
    个东西，不得混用（见 ADR-0014）。
    """
    entries = []
    for record in records:
        if record.get("record_kind") != "assertion_eval":
            continue
        judge = record.get("judge") or {}
        entries.append(
            {
                "task_id": str(record.get("task_id")),
                "trial": record.get("trial"),
                "assertion_index": record.get("assertion_index"),
                "assertion_text_sha256": record.get("assertion_text_sha256"),
                "met": record.get("met"),
                "verdict_source": record.get("verdict_source"),
                "prompt_sha256": record.get("prompt_sha256"),
                "judge": {
                    "provider": judge.get("provider"),
                    "model": judge.get("model"),
                    "revision": judge.get("revision"),
                },
            }
        )

    def _key(entry: dict) -> tuple:
        task_id = entry["task_id"]
        try:
            task_num = int(task_id)
        except (TypeError, ValueError):
            task_num = 1 << 62
        trial = entry["trial"]
        index = entry["assertion_index"]
        return (
            task_num,
            task_id,
            trial if isinstance(trial, int) else -1,
            index if isinstance(index, int) else -1,
        )

    entries.sort(key=_key)
    lines = [canonical_json(entry) for entry in entries]
    if not lines:
        return sha256_text("")
    return sha256_text("\n".join(lines) + "\n")


def compute_frozen_sha256(frozen_block: dict) -> str:
    """`frozen.json.frozen` 块的规范化 sha256（§5.5.1 `frozen_sha256`）。"""
    return sha256_canonical(frozen_block)


# --------------------------------------------------------------------------- #
# 字段表（§5.5）。值 = (类型, 是否必填)；类型后缀 "?" 表示「必填但可为 null」。
# --------------------------------------------------------------------------- #

# 公共字段（DESIGN §5.4）：每条记录都带 record_kind 与 run_id。
_COMMON: dict[str, str] = {"record_kind": "str", "run_id": "str"}

FIELD_TABLE: dict[str, dict[str, str]] = {
    "run_meta": {
        **_COMMON,
        "schema_version": "str",
        "hash_spec": "str",
        "run_id": "str",
        "exp_id": "str",
        "group": "str",
        "mode": "str",
        "data_source": "str",
        "created_at": "str",
        "upstream_commit": "str",
        "upstream_version": "str",
        "task_split": "str",
        "task_ids": "arr",
        "seed": "int?",
        "num_trials": "int",
        "max_steps": "int",
        "trace_sha256": "str",
        "frozen_sha256": "str",
    },
    "message": {
        **_COMMON,
        "task_id": "str",
        "trial": "int",
        "turn_idx": "int",
        "role": "str",
        "actor": "str",
        "content": "str?",
        "tool_calls": "arr?",
        "tool_call_id": "str?",
        "tool_error": "bool?",
        "execution_status": "str?",
        "usage": "obj?",
        "usage_raw": "obj?",  # 可选
        "generation_time_seconds": "num?",
        "timestamp": "str?",
        "cost_usd": "num?",
        "upstream_cost_usd": "num?",
        "price_table_version": "str?",
    },
    "judge_call": {
        **_COMMON,
        "task_id": "str",
        "trial": "int",
        "call_id": "str",
        "purpose": "str",
        "provider": "str",
        "model": "str",
        "revision": "str",
        "temperature": "num?",
        "reasoning_effort": "str?",
        "prompt_sha256": "str",
        "input_tokens": "int?",
        "output_tokens": "int?",
        "cached_input_tokens": "int?",
        "cache_write_input_tokens": "int?",
        "cost_usd": "num?",
        "upstream_cost_usd": "num?",
        "price_table_version": "str?",
        "latency_ms": "int?",
        "provider_request_id": "str?",  # 可选
        "response_sha256": "str?",
        "gateway": "obj?",
        "judge_retry": "bool?",
        "json_valid": "bool?",
        "retry_reason": "str?",
    },
    "assertion_eval": {
        **_COMMON,
        "task_id": "str",
        "trial": "int",
        "assertion_index": "int",
        "assertion_text": "str",
        "assertion_text_sha256": "str",
        "met": "bool",
        "justification": "str",
        "judge": "obj",
        "prompt_sha256": "str",
        "call_id": "str",
        "verdict_source": "str",
    },
    "db_snapshot": {
        **_COMMON,
        "task_id": "str",
        "trial": "int",
        "phase": "str",
        "db_sha256": "str",
        "db": "obj",
        "db_normalization": "str",
        "upstream_db_hash": "str?",
    },
    "reward": {
        **_COMMON,
        "task_id": "str",
        "trial": "int",
        "evaluated": "bool",
        "reward": "num",
        "reward_basis": "arr?",
        "reward_breakdown": "obj?",
        "db_check": "obj?",
        "action_checks": "arr?",
        "communicate_checks": "arr?",
        "env_assertions": "arr?",
        "nl_assertion_count": "int",
        "termination_reason": "str",
        "duration_seconds": "num",
        "agent_cost_usd": "num?",
        "user_cost_usd": "num?",
        "upstream_agent_cost_usd": "num?",
        "upstream_user_cost_usd": "num?",
        "agent_usage": "obj?",
        "seed": "int?",
    },
    "error": {
        **_COMMON,
        "kind": "str",
        "termination_reason": "str?",
        "missing_assertion_indices": "arr?",
        "task_id": "str?",
        "trial": "int?",
        "message": "str",
        "retryable": "bool?",
        "at": "str",
    },
    "run_end": {
        **_COMMON,
        "finished_at": "str",
        "n_simulations": "int",
        "n_scored": "int",
        "n_not_evaluated": "int",
        "n_infra_error": "int",
        "n_errors": "int",
        "tokens_by_role": "obj",
        "cost_by_role_usd": "obj",
        "cost_total_usd": "num?",
        "price_table_version": "str",
    },
}

FIELD_TABLE_V2: dict[str, dict[str, str]] = {
    "model_call": {
        **_COMMON,
        "record_sha256": "str",
        "task_id": "str",
        "trial": "int",
        "call_id": "str",
        "actor": "str",
        "model": "str",
        "provider": "str",
        "messages_sha256": "str",
        "response_sha256": "str",
        "response_content_sha256": "str?",
        "usage": "obj?",
        "cost_usd": "num?",
        "latency_ms": "int?",
        "gateway": "obj?",
        "reasoning_sha256": "str?",
        "reasoning_chars": "int?",
        "context_ref": "obj?",
        "evidence_refs": "arr",
    },
    "context": {
        **_COMMON,
        "record_sha256": "str",
        "task_id": "str",
        "trial": "int",
        "context_id": "str",
        "system_prompt_sha256": "str?",
        "history_sha256": "str?",
        "retrieved_refs": "arr",
        "skill_refs": "arr",
        "policy_version": "str?",
        "evidence_refs": "arr",
    },
    "tool_event": {
        **_COMMON,
        "record_sha256": "str",
        "task_id": "str",
        "trial": "int",
        "call_id": "str",
        "tool_name": "str",
        "candidates": "arr",
        "selected": "str?",
        "schema_sha256": "str?",
        "arguments": "obj?",
        "arguments_sha256": "str",
        "result": "obj?",
        "result_sha256": "str?",
        "error": "obj?",
        "duration_ms": "int?",
        "evidence_refs": "arr",
    },
    "environment": {
        **_COMMON,
        "record_sha256": "str",
        "task_id": "str",
        "trial": "int",
        "environment_id": "str",
        "phase": "str",
        "db_sha256": "str?",
        "db": "obj?",
        "task_sha256": "str?",
        "upstream_db_hash": "str?",
        "env_sha256": "str?",
        "evidence_refs": "arr",
    },
    "verification": {
        **_COMMON,
        "record_sha256": "str",
        "task_id": "str",
        "trial": "int",
        "verification_id": "str",
        "object": "str",
        "dimension": "str",
        "verdict": "str",
        "score": "num?",
        "severity": "str?",
        "confidence": "num?",
        "note": "str?",
        "evidence_refs": "arr",
    },
    "correction": {
        **_COMMON,
        "record_sha256": "str",
        "task_id": "str",
        "trial": "int",
        "correction_id": "str",
        "before_sha256": "str",
        "after_sha256": "str",
        "reason": "str?",
        "made_by": "str?",
        "evidence_refs": "arr",
    },
    "evaluation": {
        **_COMMON,
        "record_sha256": "str",
        "task_id": "str",
        "trial": "int",
        "case_label": "str",
        "gate": "obj",
        "dimensions": "obj",
        "native": "obj",
        "evaluator": "str?",
        "model": "str?",
        "created_at": "str?",
        "evidence_refs": "arr",
    },
}

# 枚举约束（MINOR：拼错枚举值会静默漏算 V11，故在 V3 里拦住）
ENUM_FIELDS: dict[tuple[str, str], frozenset[str]] = {
    # `A`/`B`/`C`/`D` 是实验组；`M1`–`M4` 是同一件事的里程碑写法（`docs/EXPERIMENTS.md`
    # 的 M1-1 命令与命名约定都写 `--group M1`），两种都接受但不允许自造词。
    ("run_meta", "group"): frozenset(
        {"A", "B", "C", "D", "M1", "M2", "M3", "M4", "dry-run", "calibration"}
    ),
    ("run_meta", "mode"): frozenset({"experiment", "dry-run"}),
    ("run_meta", "data_source"): frozenset({"upstream", "synthetic_fixture"}),
    ("message", "role"): frozenset({"user", "assistant", "tool"}),
    ("message", "actor"): frozenset({"agent", "user_simulator", "environment"}),
    ("assertion_eval", "verdict_source"): frozenset({"judge", "cache"}),
    ("error", "kind"): frozenset(
        {
            "infrastructure_error",
            "agent_error",
            "simulation_error",
            "judge_error",
            "judge_missing_assertion",
            "schema_error",
        }
    ),
    ("model_call", "actor"): frozenset({"agent", "user_simulator", "judge"}),
    ("verification", "verdict"): VERDICTS,
    ("evaluation", "case_label"): CASE_LABELS,
}


# 表格里标「否」（可选）的字段：缺失合法，存在则按类型校验。
OPTIONAL_FIELDS: dict[str, frozenset[str]] = {
    "message": frozenset({"usage_raw"}),
    "judge_call": frozenset(
        {
            "provider_request_id",
            "cache_write_input_tokens",
            "gateway",
            "judge_retry",
            "json_valid",
            "retry_reason",
            "attempt",
        }
    ),
    "run_end": frozenset(
        {
            "n_judge_errors",
            "n_judge_retries",
            "n_judge_calls",
            "aborted",
            "abort_reason",
        }
    ),
}


def _type_ok(value: Any, spec: str) -> bool:
    nullable = spec.endswith("?")
    base = spec.rstrip("?")
    if value is None:
        return nullable
    if base == "str":
        return isinstance(value, str)
    if base == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if base == "num":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if base == "bool":
        return isinstance(value, bool)
    if base == "obj":
        return isinstance(value, dict)
    if base == "arr":
        return isinstance(value, list)
    raise AssertionError(f"unknown spec {spec}")


# --------------------------------------------------------------------------- #
# 校验
# --------------------------------------------------------------------------- #


def _loc(record: dict, index: int) -> str:
    kind = record.get("record_kind", "?")
    bits = [str(index), kind]
    for key in ("task_id", "trial", "turn_idx", "assertion_index", "call_id"):
        if key in record:
            bits.append(f"{key}={record[key]}")
    return "[" + " ".join(bits) + "]"


def check_fields(record: dict, index: int) -> None:
    """V3：必填字段缺失或类型错（`null` 合法取决于该字段是否可空）。"""
    kind = record.get("record_kind")
    if kind in FIELD_TABLE_V2:
        table = FIELD_TABLE_V2
    elif kind in FIELD_TABLE:
        table = FIELD_TABLE
    else:
        raise TraceValidationError("E-V3", _loc(record, index), f"未知 record_kind={kind!r}")
    spec = table[kind]
    optional = OPTIONAL_FIELDS.get(kind, frozenset())
    for field, type_spec in spec.items():
        path = f"{_loc(record, index)}.{field}"
        if field not in record and field in optional:
            continue
        if field not in record:
            raise TraceValidationError("E-V3", path, "缺少必填字段")
        if not _type_ok(record[field], type_spec) and not (
            record[field] is None and type_spec.endswith("?")
        ):
            raise TraceValidationError(
                "E-V3", path, f"类型错误：期望 {type_spec}，实际 {type(record[field]).__name__}"
            )
        allowed = ENUM_FIELDS.get((kind, field))
        if allowed is not None and not (record[field] is None and type_spec.endswith("?")):
            if record[field] not in allowed:
                raise TraceValidationError(
                    "E-V3", path, f"枚举值非法：{record[field]!r}，允许 {sorted(allowed)}"
                )


def _require(record: dict, field: str, index: int, code: str = "E-V3") -> Any:
    """取字段；缺失即报错（用于「必填且不能为 null」的规则内部访问）。"""
    if field not in record:
        # V3′：assertion_eval 缺 assertion_index 一律按 E-V3 报，不让 V5 抢
        raise TraceValidationError(
            code, f"{_loc(record, index)}.{field}", "缺少必填字段"
        )
    return record[field]


def check_v1(records: list[dict]) -> None:
    if not records:
        raise TraceValidationError("E-V1", "trace", "文件为空")
    first, last = records[0], records[-1]
    if first.get("record_kind") != "run_meta":
        raise TraceValidationError("E-V1", _loc(first, 0), "首条记录必须是 run_meta")
    if last.get("record_kind") != "run_end":
        raise TraceValidationError("E-V1", _loc(last, len(records) - 1), "末条记录必须是 run_end")
    for kind in ("run_meta", "run_end"):
        hits = [i for i, r in enumerate(records) if r.get("record_kind") == kind]
        if len(hits) != 1:
            raise TraceValidationError(
                "E-V1", kind, f"应恰好 1 条，实际 {len(hits)} 条（行号 {hits}）"
            )


def check_v2(records: list[dict], frozen: dict | None) -> None:
    run_meta = records[0]
    expected = run_meta.get("trace_sha256")
    actual = compute_trace_sha256(records)
    if expected != actual:
        raise TraceValidationError(
            "E-V2", "run_meta.trace_sha256", f"重算不符：记录 {actual}，记录声明 {expected}"
        )
    if frozen is not None:
        finish = (frozen or {}).get("finish") or {}
        frozen_trace = finish.get("trace_sha256")
        if frozen_trace is not None and frozen_trace != actual:
            raise TraceValidationError(
                "E-V2", "frozen.finish.trace_sha256", f"重算不符：记录 {actual}，frozen {frozen_trace}"
            )
        frozen_block = (frozen or {}).get("frozen")
        if frozen_block is not None:
            declared = frozen.get("frozen_sha256")
            recomputed = compute_frozen_sha256(frozen_block)
            if declared != recomputed:
                raise TraceValidationError(
                    "E-V2", "frozen.frozen_sha256", f"重算不符：记录 {recomputed}，frozen 声明 {declared}"
                )
            if run_meta.get("frozen_sha256") != recomputed:
                raise TraceValidationError(
                    "E-V2",
                    "run_meta.frozen_sha256",
                    f"与 frozen 不一致：run_meta {run_meta.get('frozen_sha256')}，重算 {recomputed}",
                )


def check_v4(records: list[dict]) -> None:
    turns: dict[tuple, list[int]] = defaultdict(list)
    for record in records:
        if record.get("record_kind") != "message":
            continue
        key = (record["task_id"], record["trial"])
        idx = record["turn_idx"]
        if idx in turns[key]:
            raise TraceValidationError("E-V4", f"task_id={key[0]} trial={key[1]}", f"turn_idx={idx} 重复")
        turns[key].append(idx)
    for key, seen in turns.items():
        expected = list(range(len(seen)))
        if sorted(seen) != expected:
            raise TraceValidationError(
                "E-V4",
                f"task_id={key[0]} trial={key[1]}",
                f"turn_idx 不连续：得到 {sorted(seen)}，期望 {expected}",
            )


def _nl_expectation(records: list[dict], key: tuple) -> int | None:
    """该 (task_id, trial) 期望的断言条数：优先 reward.nl_assertion_count（§5.5.6 派生字段）。"""
    for record in records:
        if record.get("record_kind") == "reward" and (record["task_id"], record["trial"]) == key:
            return record.get("nl_assertion_count")
    return None


def check_v5(records: list[dict]) -> None:
    seen: dict[tuple, set[int]] = defaultdict(set)
    for index, record in enumerate(records):
        if record.get("record_kind") != "assertion_eval":
            continue
        if "assertion_index" not in record:  # V3′：交给 V3
            raise TraceValidationError(
                "E-V3", f"{_loc(record, index)}.assertion_index", "缺少必填字段"
            )
        key = (record["task_id"], record["trial"])
        idx = record["assertion_index"]
        if idx < 0:
            raise TraceValidationError("E-V5", _loc(record, index), f"assertion_index={idx} 越界")
        expected = _nl_expectation(records, key)
        if expected is not None and idx >= expected:
            raise TraceValidationError(
                "E-V5", _loc(record, index), f"assertion_index={idx} ≥ nl_assertion_count={expected}"
            )
        if idx in seen[key]:
            raise TraceValidationError("E-V5", _loc(record, index), f"assertion_index={idx} 重复")
        seen[key].add(idx)


def check_v6(records: list[dict]) -> None:
    calls: dict[str, dict] = {}
    for record in records:
        if record.get("record_kind") != "judge_call":
            continue
        call_id = record["call_id"]
        if call_id in calls:
            raise TraceValidationError("E-V6", f"judge_call.call_id={call_id}", "call_id 重复")
        calls[call_id] = record
    for index, record in enumerate(records):
        if record.get("record_kind") != "assertion_eval":
            continue
        call = calls.get(record["call_id"])
        if call is None:
            raise TraceValidationError("E-V6", _loc(record, index), f"call_id={record['call_id']} 不存在")
        judge = record["judge"]
        expected_judge = {k: call[k] for k in ("provider", "model", "revision")}
        if judge != expected_judge:
            raise TraceValidationError(
                "E-V6", _loc(record, index), f"judge 三元组与 call 不一致：记录 {judge}，call {expected_judge}"
            )
        if record["prompt_sha256"] != call["prompt_sha256"]:
            raise TraceValidationError("E-V6", _loc(record, index), "prompt_sha256 与 call 不一致")


def check_v7(records: list[dict]) -> None:
    keys = (
        "run_id",
        "task_id",
        "trial",
        "assertion_index",
        "assertion_text_sha256",
        "judge",
        "prompt_sha256",
    )
    for index, record in enumerate(records):
        if record.get("record_kind") != "assertion_eval":
            continue
        for key in keys:
            if record.get(key) in (None, "", [], {}):
                raise TraceValidationError("E-V7", f"{_loc(record, index)}.{key}", "缓存键字段缺失")


def check_v8(records: list[dict]) -> None:
    counts: dict[tuple, int] = defaultdict(int)
    missing: dict[tuple, int] = defaultdict(int)
    for record in records:
        kind = record.get("record_kind")
        if kind == "assertion_eval":
            counts[(record["task_id"], record["trial"])] += 1
        elif kind == "error" and record.get("kind") == "judge_missing_assertion":
            key = (record.get("task_id"), record.get("trial"))
            missing[key] += len(record.get("missing_assertion_indices") or [])
    for record in records:
        if record.get("record_kind") != "reward" or not record.get("evaluated"):
            continue
        key = (record["task_id"], record["trial"])
        expected = record.get("nl_assertion_count") or 0
        got = counts.get(key, 0) + missing.get(key, 0)
        if got != expected:
            raise TraceValidationError(
                "E-V8",
                f"task_id={key[0]} trial={key[1]}",
                f"断言条数不符：assertion_eval={counts.get(key, 0)} + missing={missing.get(key, 0)} != nl_assertion_count={expected}",
            )


def check_v9(records: list[dict], frozen: dict | None) -> None:
    expected_version = None
    if frozen:
        expected_version = ((frozen.get("frozen") or {}).get("pricing") or {}).get("version")
    for index, record in enumerate(records):
        if "cost_usd" not in record:
            continue
        if record.get("cost_usd") is None:
            continue
        version = record.get("price_table_version")
        path = f"{_loc(record, index)}.price_table_version"
        if version is None:
            raise TraceValidationError("E-V9", path, "cost_usd 非 null 但 price_table_version 为 null")
        if expected_version is not None and version != expected_version:
            raise TraceValidationError(
                "E-V9", path, f"与 frozen 不一致：记录 {version}，frozen {expected_version}"
            )


def check_v10(records: list[dict]) -> None:
    run_meta = records[0]
    if run_meta.get("mode") != "dry-run":
        return
    if run_meta.get("data_source") != "synthetic_fixture":
        raise TraceValidationError(
            "E-V10",
            "run_meta.data_source",
            f"dry-run 必须用 synthetic_fixture，实际 {run_meta.get('data_source')!r}",
        )


def check_v11(records: list[dict]) -> None:
    rewards: dict[tuple, int] = defaultdict(int)
    infra: dict[tuple, int] = defaultdict(int)
    judge: dict[tuple, int] = defaultdict(int)
    for record in records:
        kind = record.get("record_kind")
        if kind == "reward":
            rewards[(record["task_id"], record["trial"])] += 1
        elif kind == "error" and record.get("kind") == "infrastructure_error":
            infra[(record.get("task_id"), record.get("trial"))] += 1
        elif kind == "error" and record.get("kind") == "judge_error":
            judge[(record.get("task_id"), record.get("trial"))] += 1
    for key in set(rewards) | set(infra) | set(judge):
        if rewards[key] and (infra[key] or judge[key]):
            raise TraceValidationError(
                "E-V11",
                f"task_id={key[0]} trial={key[1]}",
                "同时有 reward 与 infrastructure_error/judge_error",
            )
        if infra[key] and judge[key]:
            raise TraceValidationError(
                "E-V11",
                f"task_id={key[0]} trial={key[1]}",
                "同时有 infrastructure_error 与 judge_error",
            )
        if rewards[key] > 1:
            raise TraceValidationError(
                "E-V11", f"task_id={key[0]} trial={key[1]}", f"reward 重复 {rewards[key]} 条"
            )
        if infra[key] > 1:
            raise TraceValidationError(
                "E-V11", f"task_id={key[0]} trial={key[1]}", f"infrastructure_error 重复 {infra[key]} 条"
            )
        if judge[key] > 1:
            raise TraceValidationError(
                "E-V11", f"task_id={key[0]} trial={key[1]}", f"judge_error 重复 {judge[key]} 条"
            )

    run_meta, run_end = records[0], records[-1]

    # 期望集合 = task_ids × range(num_trials)：必须逐 key 对上，不能只比总数
    # （否则串 run、task_id 拼错、丢一题换一题都能静默通过，M0-5a 会少算 TSR 分母）
    expected_keys = {
        (str(task_id), trial)
        for task_id in run_meta["task_ids"]
        for trial in range(int(run_meta["num_trials"]))
    }
    actual_keys = set(rewards) | set(infra) | set(judge)
    missing = sorted(expected_keys - actual_keys)
    extra = sorted(actual_keys - expected_keys)
    if missing:
        raise TraceValidationError(
            "E-V11",
            "task,trial",
            f"缺少 {len(missing)} 个 trial 的 reward/infra/judge_error 记录，首个 {missing[0]}",
        )
    if extra:
        raise TraceValidationError(
            "E-V11",
            "task,trial",
            f"多出 {len(extra)} 个不在 task_ids×num_trials 内，首个 {extra[0]}",
        )

    expected = len(run_meta["task_ids"]) * run_meta["num_trials"]
    n_reward = sum(rewards.values())
    n_infra = sum(infra.values())
    n_judge = sum(judge.values())
    n_not_evaluated = (
        sum(1 for r in records if r.get("record_kind") == "reward" and not r.get("evaluated"))
        + n_judge
    )
    checks = {
        "n_scored": (run_end.get("n_scored"), n_reward),
        "n_not_evaluated": (run_end.get("n_not_evaluated"), n_not_evaluated),
        "n_infra_error": (run_end.get("n_infra_error"), n_infra),
        "n_simulations": (run_end.get("n_simulations"), expected),
    }
    # 旧 trace 没有 n_judge_errors 字段；只有新 trace 显式写入才校验。
    if "n_judge_errors" in run_end:
        checks["n_judge_errors"] = (run_end.get("n_judge_errors"), n_judge)
    for field, (declared, actual) in checks.items():
        if declared != actual:
            raise TraceValidationError(
                "E-V11", f"run_end.{field}", f"声明 {declared}，实际 {actual}"
            )
    if n_reward + n_infra + n_judge != expected:
        raise TraceValidationError(
            "E-V11",
            "run_end",
            f"n_scored + n_infra_error + n_judge_error = {n_reward} + {n_infra} + {n_judge} "
            f"!= task_ids × num_trials = {expected}",
        )


def check_v12(records: list[dict]) -> None:
    declared: dict[tuple, set[str]] = defaultdict(set)
    for index, record in enumerate(records):
        if record.get("record_kind") != "message":
            continue
        for call in record.get("tool_calls") or []:
            if not isinstance(call, dict) or "id" not in call:
                raise TraceValidationError("E-V12", f"{_loc(record, index)}.tool_calls", "缺少 id")
            key = (record["task_id"], record["trial"])
            if call["id"] in declared[key]:
                raise TraceValidationError(
                    "E-V12", _loc(record, index), f"tool_call_id={call['id']} 重复"
                )
            declared[key].add(call["id"])
    answered: dict[tuple, set[str]] = defaultdict(set)
    for index, record in enumerate(records):
        if record.get("record_kind") != "message" or record.get("tool_call_id") is None:
            continue
        key = (record["task_id"], record["trial"])
        call_id = record["tool_call_id"]
        if call_id in answered[key]:
            raise TraceValidationError(
                "E-V12", _loc(record, index), f"tool_call_id={call_id} 有重复 tool 消息"
            )
        answered[key].add(call_id)
    for key, ids in answered.items():
        dangling = ids - declared[key]
        if dangling:
            raise TraceValidationError(
                "E-V12", f"task_id={key[0]} trial={key[1]}", f"tool 消息指向不存在的 tool_call：{sorted(dangling)}"
            )


def check_v14(records: list[dict]) -> None:
    """V14：`judge_call` 的 `temperature` 与 `reasoning_effort` 至少一个非 null。

    DESIGN §5.5.3：两者都为 null 说明「不知道 judge 用什么采样参数」，
    这种记录会让 M1-3 的缓存键与复现失效，故直接拒绝。
    """
    for index, record in enumerate(records):
        if record.get("record_kind") != "judge_call":
            continue
        if record.get("temperature") is None and record.get("reasoning_effort") is None:
            raise TraceValidationError(
                "E-V14",
                _loc(record, index),
                "temperature 与 reasoning_effort 不能同时为 null",
            )


def check_v13(records: list[dict]) -> None:
    costs: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    measurable: dict[tuple, set[str]] = defaultdict(set)
    for record in records:
        if record.get("record_kind") != "message":
            continue
        role = record.get("actor")
        key = (record["task_id"], record["trial"])
        if record.get("cost_usd") is not None:
            costs[key][role] += record["cost_usd"]
            measurable[key].add(role)
    for index, record in enumerate(records):
        if record.get("record_kind") != "reward":
            continue
        key = (record["task_id"], record["trial"])
        for field, role in (("agent_cost_usd", "agent"), ("user_cost_usd", "user_simulator")):
            declared = record.get(field)
            if declared is None:
                continue
            actual = costs[key][role]
            if abs(declared - actual) > 1e-9:
                raise TraceValidationError(
                    "E-V13", f"{_loc(record, index)}.{field}", f"声明 {declared}，消息汇总 {actual}"
                )
    run_end = records[-1]
    declared_total = run_end.get("cost_total_usd")
    if declared_total is not None:
        by_role = run_end.get("cost_by_role_usd") or {}
        parts = [by_role.get(r) for r in ("agent", "user_simulator", "judge")]
        if any(p is None for p in parts):
            raise TraceValidationError(
                "E-V13", "run_end.cost_total_usd", "cost_by_role_usd 有 null 却给了 total"
            )
        if abs(declared_total - sum(parts)) > 1e-9:
            raise TraceValidationError(
                "E-V13", "run_end.cost_total_usd", f"声明 {declared_total}，三项之和 {sum(parts)}"
            )


def compute_record_sha256(record: dict) -> str:
    """单条 v2 记录的内容 hash（排除 `record_sha256` 自身）。"""
    body = {key: value for key, value in record.items() if key != "record_sha256"}
    return sha256_canonical(body)


def _iter_forbidden_reasoning(obj: Any, prefix: str = "") -> Iterator[str]:
    if isinstance(obj, dict):
        for key, value in obj.items():
            path = f"{prefix}.{key}" if prefix else key
            if (
                key.lower() in FORBIDDEN_REASONING_KEYS
                and isinstance(value, str)
                and value.strip()
            ):
                yield path
            yield from _iter_forbidden_reasoning(value, path)
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            yield from _iter_forbidden_reasoning(value, f"{prefix}[{index}]")


def _check_refs(
    refs: Any, known: dict[str, dict], index: int, path: str
) -> None:
    if not isinstance(refs, list):
        raise TraceValidationError("E-V15", path, "evidence_refs 必须是数组")
    for ref in refs:
        if not isinstance(ref, dict):
            raise TraceValidationError("E-V15", path, f"引用不是 object：{ref!r}")
        target = ref.get("record_sha256")
        kind = ref.get("record_kind")
        if not isinstance(target, str) or target not in known:
            raise TraceValidationError(
                "E-V15", path, f"引用未指向更早记录：{target!r}（只允许后向引用）"
            )
        if kind != known[target].get("record_kind"):
            raise TraceValidationError(
                "E-V15", path, f"引用 kind={kind!r} 与目标 {known[target].get('record_kind')!r} 不符"
            )
        locator = ref.get("locator")
        if isinstance(locator, dict):
            for key, value in locator.items():
                if known[target].get(key) != value:
                    raise TraceValidationError(
                        "E-V15", path, f"引用 locator.{key}={value!r} 与目标记录不符"
                    )


def check_v15(records: list[dict]) -> None:
    """V15：v2 记录 hash 可复算、evidence_refs 后向可解、九维条目合法、不含推理正文。"""
    known: dict[str, dict] = {}
    for index, record in enumerate(records):
        kind = record.get("record_kind")
        if kind not in V2_RECORD_KINDS:
            continue
        loc = _loc(record, index)
        declared = record.get("record_sha256")
        actual = compute_record_sha256(record)
        if declared != actual:
            raise TraceValidationError(
                "E-V15", f"{loc}.record_sha256", f"重算不符：{actual}，声明 {declared}"
            )
        for path in _iter_forbidden_reasoning(record):
            raise TraceValidationError("E-V16", f"{loc}.{path}", "不得写入内部推理正文，只存哈希")
        _check_refs(record.get("evidence_refs"), known, index, f"{loc}.evidence_refs")
        if kind == "verification":
            dimension = record.get("dimension")
            if dimension not in DIMENSIONS and dimension != "native":
                raise TraceValidationError(
                    "E-V15", f"{loc}.dimension", f"未知维度 {dimension!r}"
                )
        if kind == "evaluation":
            gate = record.get("gate")
            if not isinstance(gate, dict) or not isinstance(gate.get("hard_gate_hit"), bool):
                raise TraceValidationError(
                    "E-V15", f"{loc}.gate", "gate 必须是 {hard_gate_hit: bool, reasons: [...]}"
                )
            dimensions = record.get("dimensions")
            if not isinstance(dimensions, dict):
                raise TraceValidationError("E-V15", f"{loc}.dimensions", "必须是 object")
            for name, entry in dimensions.items():
                if name not in DIMENSIONS:
                    raise TraceValidationError(
                        "E-V15", f"{loc}.dimensions.{name}", f"未知维度 {name!r}"
                    )
                if not isinstance(entry, dict):
                    raise TraceValidationError(
                        "E-V15", f"{loc}.dimensions.{name}", "维度条目必须是 object"
                    )
                if entry.get("verdict") not in VERDICTS:
                    raise TraceValidationError(
                        "E-V15", f"{loc}.dimensions.{name}.verdict", f"非法判定 {entry.get('verdict')!r}"
                    )
                confidence = entry.get("confidence")
                if confidence is not None and not (0.0 <= float(confidence) <= 1.0):
                    raise TraceValidationError(
                        "E-V15", f"{loc}.dimensions.{name}.confidence", "confidence 必须在 [0,1]"
                    )
                _check_refs(
                    entry.get("evidence_refs"),
                    known,
                    index,
                    f"{loc}.dimensions.{name}.evidence_refs",
                )
        known[declared] = record


def check_v16(records: list[dict]) -> None:
    """V16：每 task×trial 覆盖 Context/Model Call/Environment/Evaluation；Tools/Verification 全 run 至少各 1 条。

    Verification 不强求每题都有：只有 DB reward、没有 NL assertion 的任务（如 a1 的 task 99）
    在 v1 里本来就合法，v2 不能因此拒绝导出。
    """
    run_meta = records[0]
    keys = {
        (str(task_id), trial)
        for task_id in run_meta["task_ids"]
        for trial in range(run_meta["num_trials"])
    }
    seen: dict[tuple, set[str]] = defaultdict(set)
    has_tool = False
    for record in records:
        kind = record.get("record_kind")
        if kind in V2_RECORD_KINDS:
            seen[(str(record.get("task_id")), record.get("trial"))].add(kind)
            if kind == "tool_event":
                has_tool = True
    required = {"context", "model_call", "environment", "evaluation"}
    assertion_counts: dict[tuple, int] = {}
    for record in records:
        if record.get("record_kind") == "evaluation":
            key = (str(record.get("task_id")), record.get("trial"))
            native = record.get("native") or {}
            assertion_counts[key] = int(native.get("assertion_count") or 0)
    for key in sorted(keys):
        missing = required - seen.get(key, set())
        if missing:
            raise TraceValidationError(
                "E-V17",
                f"task_id={key[0]} trial={key[1]}",
                f"缺少 {sorted(missing)} 的 v2 记录",
            )
        # reward_basis 条件：该 trial 有 NL 断言（assertion_count>0）才要求 verification；
        # 仅 DB reward 的 trial（a1 task99）合法地没有 verification。
        if assertion_counts.get(key, 0) > 0 and "verification" not in seen.get(key, set()):
            raise TraceValidationError(
                "E-V17",
                f"task_id={key[0]} trial={key[1]}",
                "有 NL 断言但缺少 verification 记录",
            )
    if not has_tool:
        raise TraceValidationError("E-V17", "tool_event", "整个 run 没有任何 tool_event")


def validate_records(records: list[dict], frozen: dict | None = None) -> dict:
    """跑 V1–V16；通过则返回摘要，违反则抛 `TraceValidationError`。"""
    if not isinstance(records, list) or not records:
        raise TraceValidationError("E-V1", "trace", "没有任何记录")
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise TraceValidationError("E-V3", f"[{index}]", f"记录必须是 object，实际 {type(record).__name__}")
        check_fields(record, index)
    check_v1(records)
    check_v2(records, frozen)
    if records[0].get("schema_version") == TRACE_V2_SCHEMA_VERSION:
        check_v15(records)
        check_v16(records)
        run_meta = records[0]
        return {
            "n_records": len(records),
            "run_id": run_meta["run_id"],
            "trace_sha256": run_meta["trace_sha256"],
            "n_simulations": len(run_meta["task_ids"]) * run_meta["num_trials"],
            "schema_version": TRACE_V2_SCHEMA_VERSION,
        }
    check_v10(records)
    check_v4(records)
    check_v5(records)
    check_v6(records)
    check_v7(records)
    check_v8(records)
    check_v9(records, frozen)
    check_v11(records)
    check_v12(records)
    check_v13(records)
    check_v14(records)
    run_meta = records[0]
    return {
        "n_records": len(records),
        "run_id": run_meta["run_id"],
        "trace_sha256": run_meta["trace_sha256"],
        "n_simulations": len(run_meta["task_ids"]) * run_meta["num_trials"],
    }


def load_trace(path: Path) -> list[dict]:
    records: list[dict] = []
    with path.open("r", encoding="utf-8") as handle:
        for lineno, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise TraceValidationError("E-V3", f"{path}:{lineno}", f"不是合法 JSON：{exc}") from exc
    return records


def validate_trace(path: Path, frozen_path: Path | None = None) -> dict:
    frozen = None
    if frozen_path is not None:
        frozen = json.loads(frozen_path.read_text(encoding="utf-8"))
    return validate_records(load_trace(path), frozen)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="validate_trace", description="校验 trace.jsonl（DESIGN §5.9）")
    parser.add_argument("trace", type=Path, help="trace.jsonl 路径")
    parser.add_argument("--frozen", type=Path, default=None, help="同 run 的 frozen.json（可选，启用 V2/V9 对账）")
    args = parser.parse_args(argv)
    try:
        summary = validate_trace(args.trace, args.frozen)
    except TraceValidationError as exc:
        print(exc.render(), file=sys.stderr)
        return 1
    print(
        f"OK: 1 run, {summary['n_records']} records, run_id={summary['run_id']}, "
        f"trace_sha256={summary['trace_sha256']}"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
