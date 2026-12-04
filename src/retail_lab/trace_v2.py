"""M1-7 Trace v2：schema 之外的可写 recorder 与 v1→v2 只读导出。

设计见 `docs/M1-7-TRACE-V2.md`。要点：
- v2 是**新增**记录类型（`model_call` / `context` / `tool_event` /
  `environment` / `verification` / `correction` / `evaluation`），
  旧 `trace.jsonl` 与 frozen 均不改写；旧 trace 仍由 `trace.validate_trace` 读。
- 每条 v2 记算 `record_sha256`（canonical JSON，排除自身），
  `evidence_refs` 只允许指向**更早**记录，校验见 `trace.check_v15`。
- 内部推理只存 `reasoning_sha256` / `reasoning_chars`，正文一律不落盘。
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from .trace import (
    DIMENSIONS,
    RECORD_HASH_SPEC,
    TRACE_V2_SCHEMA_VERSION,
    canonical_json,
    compute_record_sha256,
    compute_trace_sha256,
    sha256_canonical,
    sha256_text,
)

_LOCATOR_KEYS = (
    "task_id",
    "trial",
    "call_id",
    "turn_idx",
    "assertion_index",
    "verification_id",
    "correction_id",
    "environment_id",
    "context_id",
)


def evidence_ref(record: dict) -> dict:
    """把一条已写记录变成 evidence_ref（只放 hash/kind/定位，不放正文）。"""
    locator = {
        key: record[key]
        for key in _LOCATOR_KEYS
        if record.get(key) is not None
    }
    return {
        "record_sha256": record["record_sha256"],
        "record_kind": record["record_kind"],
        "locator": locator,
    }


def _as_obj(value: Any) -> dict | None:
    if value is None:
        return None
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return {"raw": value}
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    return {"value": value}


class TraceV2Recorder:
    """内存聚合、`finish()` 一次性写 JSONL 的 v2 recorder。

    一次性写是为了 `run_meta.trace_sha256` 能覆盖全部记录（含 `record_sha256`）；
    单条记录在 emit 时即固定 hash，`evidence_refs` 引用先生成的记录。
    """

    def __init__(
        self,
        *,
        run_id: str,
        exp_id: str,
        group: str,
        mode: str = "experiment",
        data_source: str = "upstream",
        created_at: str,
        upstream_commit: str,
        upstream_version: str,
        task_split: str,
        task_ids: list[str],
        seed: int | None,
        num_trials: int,
        max_steps: int,
        frozen_sha256: str,
        source_run_id: str | None = None,
    ) -> None:
        self.run_id = run_id
        self.records: list[dict] = []
        self._meta = {
            "record_kind": "run_meta",
            "run_id": run_id,
            "schema_version": TRACE_V2_SCHEMA_VERSION,
            "hash_spec": "sha256-canonical-lines-v1",
            "record_hash_spec": RECORD_HASH_SPEC,
            "exp_id": exp_id,
            "group": group,
            "mode": mode,
            "data_source": data_source,
            "created_at": created_at,
            "upstream_commit": upstream_commit,
            "upstream_version": upstream_version,
            "task_split": task_split,
            "task_ids": list(task_ids),
            "seed": seed,
            "num_trials": num_trials,
            "max_steps": max_steps,
            "trace_sha256": "",
            "frozen_sha256": frozen_sha256,
        }
        if source_run_id is not None:
            self._meta["source_run_id"] = source_run_id
        self._finished = False

    # -- 基础 -------------------------------------------------------------
    def _emit(self, kind: str, payload: dict) -> dict:
        if self._finished:
            raise RuntimeError("TraceV2Recorder 已 finish，不能再写")
        record = {"record_kind": kind, "run_id": self.run_id, **payload}
        record["record_sha256"] = compute_record_sha256(record)
        self.records.append(record)
        return record

    def refs(self, *records: dict | None) -> list[dict]:
        return [evidence_ref(record) for record in records if record]

    # -- 七类记录 ---------------------------------------------------------
    def model_call(
        self,
        *,
        task_id: str,
        trial: int,
        call_id: str,
        actor: str,
        model: str,
        provider: str,
        messages_sha256: str,
        response_sha256: str,
        response_content_sha256: str | None = None,
        usage: dict | None = None,
        cost_usd: float | None = None,
        latency_ms: int | None = None,
        gateway: dict | None = None,
        reasoning_sha256: str | None = None,
        reasoning_chars: int | None = None,
        context: dict | None = None,
    ) -> dict:
        return self._emit(
            "model_call",
            {
                "task_id": str(task_id),
                "trial": trial,
                "call_id": call_id,
                "actor": actor,
                "model": model,
                "provider": provider,
                "messages_sha256": messages_sha256,
                "response_sha256": response_sha256,
                "response_content_sha256": response_content_sha256,
                "usage": usage,
                "cost_usd": cost_usd,
                "latency_ms": latency_ms,
                "gateway": gateway,
                "reasoning_sha256": reasoning_sha256,
                "reasoning_chars": reasoning_chars,
                "context_ref": evidence_ref(context) if context else None,
                "evidence_refs": self.refs(context),
            },
        )

    def context(
        self,
        *,
        task_id: str,
        trial: int,
        context_id: str,
        system_prompt_sha256: str | None = None,
        history_sha256: str | None = None,
        retrieved_refs: list[dict] | None = None,
        skill_refs: list[dict] | None = None,
        policy_version: str | None = None,
        evidence_refs: list[dict] | None = None,
    ) -> dict:
        return self._emit(
            "context",
            {
                "task_id": str(task_id),
                "trial": trial,
                "context_id": context_id,
                "system_prompt_sha256": system_prompt_sha256,
                "history_sha256": history_sha256,
                "retrieved_refs": retrieved_refs or [],
                "skill_refs": skill_refs or [],
                "policy_version": policy_version,
                "evidence_refs": evidence_refs or [],
            },
        )

    def tool_event(
        self,
        *,
        task_id: str,
        trial: int,
        call_id: str,
        tool_name: str,
        candidates: list[Any] | None = None,
        selected: str | None = None,
        schema_sha256: str | None = None,
        arguments: dict | None = None,
        result: dict | None = None,
        error: dict | None = None,
        duration_ms: int | None = None,
        evidence_refs: list[dict] | None = None,
    ) -> dict:
        arguments = _as_obj(arguments)
        result = _as_obj(result)
        return self._emit(
            "tool_event",
            {
                "task_id": str(task_id),
                "trial": trial,
                "call_id": call_id,
                "tool_name": tool_name,
                "candidates": candidates or [],
                "selected": selected,
                "schema_sha256": schema_sha256,
                "arguments": arguments,
                "arguments_sha256": sha256_canonical(arguments or {}),
                "result": result,
                "result_sha256": sha256_canonical(result) if result is not None else None,
                "error": error,
                "duration_ms": duration_ms,
                "evidence_refs": evidence_refs or [],
            },
        )

    def environment(
        self,
        *,
        task_id: str,
        trial: int,
        environment_id: str,
        phase: str,
        db_sha256: str | None = None,
        db: dict | None = None,
        task_sha256: str | None = None,
        upstream_db_hash: str | None = None,
        env_sha256: str | None = None,
        evidence_refs: list[dict] | None = None,
    ) -> dict:
        return self._emit(
            "environment",
            {
                "task_id": str(task_id),
                "trial": trial,
                "environment_id": environment_id,
                "phase": phase,
                "db_sha256": db_sha256,
                "db": db,
                "task_sha256": task_sha256,
                "upstream_db_hash": upstream_db_hash,
                "env_sha256": env_sha256,
                "evidence_refs": evidence_refs or [],
            },
        )

    def verification(
        self,
        *,
        task_id: str,
        trial: int,
        verification_id: str,
        object: str,
        dimension: str,
        verdict: str,
        evidence_refs: list[dict],
        score: float | None = None,
        severity: str | None = None,
        confidence: float | None = None,
        note: str | None = None,
    ) -> dict:
        return self._emit(
            "verification",
            {
                "task_id": str(task_id),
                "trial": trial,
                "verification_id": verification_id,
                "object": object,
                "dimension": dimension,
                "verdict": verdict,
                "score": score,
                "severity": severity,
                "confidence": confidence,
                "note": note,
                "evidence_refs": evidence_refs,
            },
        )

    def correction(
        self,
        *,
        task_id: str,
        trial: int,
        correction_id: str,
        before_sha256: str,
        after_sha256: str,
        evidence_refs: list[dict],
        reason: str | None = None,
        made_by: str | None = None,
    ) -> dict:
        return self._emit(
            "correction",
            {
                "task_id": str(task_id),
                "trial": trial,
                "correction_id": correction_id,
                "before_sha256": before_sha256,
                "after_sha256": after_sha256,
                "reason": reason,
                "made_by": made_by,
                "evidence_refs": evidence_refs,
            },
        )

    def evaluation(
        self,
        *,
        task_id: str,
        trial: int,
        case_label: str,
        gate: dict,
        dimensions: dict,
        native: dict,
        evidence_refs: list[dict] | None = None,
        evaluator: str | None = None,
        model: str | None = None,
        created_at: str | None = None,
    ) -> dict:
        return self._emit(
            "evaluation",
            {
                "task_id": str(task_id),
                "trial": trial,
                "case_label": case_label,
                "gate": gate,
                "dimensions": dimensions,
                "native": native,
                "evaluator": evaluator,
                "model": model,
                "created_at": created_at,
                "evidence_refs": evidence_refs or [],
            },
        )

    # -- 收尾 -------------------------------------------------------------
    def finish(
        self,
        *,
        finished_at: str,
        n_simulations: int,
        n_scored: int,
        n_not_evaluated: int,
        n_infra_error: int,
        n_errors: int,
        tokens_by_role: dict,
        cost_by_role_usd: dict,
        cost_total_usd: float | None,
        price_table_version: str,
    ) -> list[dict]:
        run_end = {
            "record_kind": "run_end",
            "run_id": self.run_id,
            "finished_at": finished_at,
            "n_simulations": n_simulations,
            "n_scored": n_scored,
            "n_not_evaluated": n_not_evaluated,
            "n_infra_error": n_infra_error,
            "n_errors": n_errors,
            "tokens_by_role": tokens_by_role,
            "cost_by_role_usd": cost_by_role_usd,
            "cost_total_usd": cost_total_usd,
            "price_table_version": price_table_version,
        }
        records = [dict(self._meta), *self.records, run_end]
        records[0]["trace_sha256"] = compute_trace_sha256(records)
        self.records = records
        self._finished = True
        return records

    def write(self, path: Path) -> None:
        if not self._finished:
            raise RuntimeError("finish() 后才能写文件")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as handle:
            for record in self.records:
                handle.write(canonical_json(record) + "\n")


# --------------------------------------------------------------------------- #
# v1 → v2 只读导出（不碰原 trace / frozen）
# --------------------------------------------------------------------------- #


def _history_sha(messages: list[dict], upto: int) -> str:
    return sha256_canonical(
        [
            {"role": m.get("role"), "content": m.get("content")}
            for m in messages[:upto]
        ]
    )


def _message_sha(message: dict) -> str:
    # M4 P0 收尾：tool_calls 空值归一（[]≡None）+ 字段投影（id/name/
    # arguments），否则在线/离线 response_sha256 不可比（Evaluator 漏项 2）。
    tool_calls = message.get("tool_calls") or None
    if tool_calls:
        tool_calls = [
            {"id": c.get("id"), "name": c.get("name"),
             "arguments": c.get("arguments")}
            for c in tool_calls
        ]
    return sha256_canonical(
        {
            "role": message.get("role"),
            "content": message.get("content"),
            "tool_calls": tool_calls,
        }
    )


def export_from_v1(records: list[dict], frozen: dict | None = None) -> list[dict]:
    """把一条已冻结的 v1 trace 转成 v2 记录（只读，结果由调用方决定是否落盘）。"""
    meta = records[0]
    grouped: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for record in records:
        if record.get("record_kind") == "message":
            grouped[(str(record["task_id"]), record["trial"])].append(record)

    recorder = TraceV2Recorder(
        run_id=str(meta["run_id"]) + "-tracev2",
        exp_id=str(meta["exp_id"]),
        group=str(meta["group"]),
        mode=str(meta["mode"]),
        data_source=str(meta["data_source"]),
        created_at=str(meta["created_at"]),
        upstream_commit=str(meta["upstream_commit"]),
        upstream_version=str(meta["upstream_version"]),
        task_split=str(meta["task_split"]),
        task_ids=[str(x) for x in meta["task_ids"]],
        seed=meta.get("seed"),
        num_trials=int(meta["num_trials"]),
        max_steps=int(meta["max_steps"]),
        frozen_sha256=str(meta.get("frozen_sha256") or ""),
        source_run_id=str(meta["run_id"]),
    )

    frozen_block = (frozen or {}).get("frozen") or {}
    role_models = {
        "agent": (frozen_block.get("agent") or {}).get("model"),
        "user_simulator": (frozen_block.get("user_simulator") or {}).get("model"),
        "judge": (
            ((frozen_block.get("judges") or {}).get("nl_assertions") or {}).get("model")
        ),
    }

    def _role_model(actor: str) -> tuple[str, str]:
        raw = role_models.get(actor)
        if not isinstance(raw, str) or not raw:
            return "unknown", "unknown"
        provider, sep, name = raw.partition("/")
        return (name, provider) if sep and name else (raw, "unknown")

    judge_calls_by_key: dict[tuple[str, int], list[dict]] = defaultdict(list)
    verification_records: dict[tuple[str, int], list[dict]] = defaultdict(list)
    environments: dict[tuple[str, int], list[dict]] = defaultdict(list)
    tool_calls: dict[str, tuple[dict, str]] = {}
    message_refs: dict[tuple[str, int, int], dict] = {}

    for (task_id, trial), messages in grouped.items():
        key = (task_id, trial)
        prefix = f"{task_id}-{trial}"
        first_call = next(
            (
                turn
                for turn, message in enumerate(messages)
                if message.get("usage") is not None
            ),
            len(messages),
        )
        ctx = recorder.context(
            task_id=task_id,
            trial=trial,
            context_id=f"{prefix}-ctx",
            system_prompt_sha256=None,
            history_sha256=_history_sha(messages, first_call),
        )
        for turn, message in enumerate(messages):
            actor = message.get("actor")
            if message.get("usage") is not None and actor in ("agent", "user_simulator"):
                model, provider = _role_model(str(actor))
                call = recorder.model_call(
                    task_id=task_id,
                    trial=trial,
                    call_id=f"{prefix}-msg-{turn}",
                    actor=str(actor),
                    model=model,
                    provider=provider,
                    messages_sha256=_history_sha(messages, turn),
                    response_sha256=_message_sha(message),
                    response_content_sha256=sha256_text(message.get("content") or ""),
                    usage=message.get("usage"),
                    cost_usd=message.get("cost_usd"),
                    latency_ms=(
                        int(message["generation_time_seconds"] * 1000)
                        if isinstance(message.get("generation_time_seconds"),
                                     (int, float))
                        else None
                    ),  # M4 P0 收尾：v1 message 实有该观测点，换算补值不再记 null
                    gateway=message.get("gateway"),
                    context=ctx,
                )
                message_refs[(task_id, trial, turn)] = call
            elif message.get("role") == "tool":
                call_id = str(message.get("tool_call_id"))
                previous = tool_calls.get(f"{prefix}:{call_id}")
                recorder.tool_event(
                    task_id=task_id,
                    trial=trial,
                    call_id=call_id,
                    tool_name=previous[1] if previous else "unknown",
                    candidates=[],
                    selected=None,
                    arguments=None,
                    result={"content": message.get("content")},
                    evidence_refs=recorder.refs(
                        previous[0] if previous else None,
                        message_refs.get((task_id, trial, turn - 1)),
                    ),
                )
            for call in message.get("tool_calls") or []:
                function = (call or {}).get("function") or {}
                name = str((call or {}).get("name") or function.get("name") or "unknown")
                arguments = (
                    (call or {}).get("arguments")
                    if "arguments" in (call or {})
                    else function.get("arguments")
                )
                event = recorder.tool_event(
                    task_id=task_id,
                    trial=trial,
                    call_id=str((call or {}).get("id")),
                    tool_name=name,
                    candidates=[],
                    selected=name,
                    arguments=arguments,
                    evidence_refs=recorder.refs(
                        message_refs.get((task_id, trial, turn))
                    ),
                )
                tool_calls[f"{prefix}:{(call or {}).get('id')}"] = (event, name)

    # 先落 environment：v1 的 db_snapshot 在 reward 之后，但 v2 的 evaluation 要
    # 把 environment 当证据（只允许后向引用），因此导出时把 environment 前移。
    for record in records:
        if record.get("record_kind") != "db_snapshot":
            continue
        task_id = str(record.get("task_id"))
        trial = record.get("trial")
        environments[(task_id, trial)].append(
            recorder.environment(
                task_id=task_id,
                trial=trial,
                environment_id=f"{record.get('phase')}-{task_id}-{trial}",
                phase=str(record.get("phase")),
                db_sha256=record.get("db_sha256"),
                db=record.get("db"),
                upstream_db_hash=record.get("upstream_db_hash"),
            )
        )

    for record in records:
        kind = record.get("record_kind")
        task_id = str(record.get("task_id"))
        trial = record.get("trial")
        key = (task_id, trial)
        if kind == "db_snapshot":
            continue
        if kind == "judge_call":
            call = recorder.model_call(
                task_id=task_id,
                trial=trial,
                call_id=f"{task_id}-{trial}-judge-{record.get('call_id')}",
                actor="judge",
                model=_role_model("judge")[0],
                provider=_role_model("judge")[1],
                messages_sha256=str(record.get("prompt_sha256")),
                response_sha256=str(record.get("response_sha256") or ""),
                response_content_sha256=None,
                usage={
                    "input_tokens": record.get("input_tokens"),
                    "output_tokens": record.get("output_tokens"),
                    "cached_input_tokens": record.get("cached_input_tokens"),
                    "cache_write_input_tokens": record.get("cache_write_input_tokens"),
                },
                cost_usd=record.get("cost_usd"),
                latency_ms=record.get("latency_ms"),
                gateway=record.get("gateway"),
            )
            judge_calls_by_key[key].append(call)
        elif kind == "assertion_eval":
            refs = [
                call
                for call in judge_calls_by_key[key]
                if call["call_id"].endswith(str(record.get("call_id")))
            ]
            verification_records[key].append(
                recorder.verification(
                    task_id=task_id,
                    trial=trial,
                    verification_id=f"{task_id}-{trial}-assert-{record.get('assertion_index')}",
                    object="nl_assertion",
                    dimension="native",
                    verdict="PASS" if record.get("met") else "FAIL",
                    score=1.0 if record.get("met") else 0.0,
                    severity=None,
                    confidence=None,
                    note=None,
                    evidence_refs=recorder.refs(*refs),
                )
            )
        elif kind == "reward":
            evidence = recorder.refs(
                *environments[key], *verification_records[key]
            )
            recorder.evaluation(
                task_id=task_id,
                trial=trial,
                case_label="Good" if float(record.get("reward") or 0) >= 1.0 else "Bad",
                gate={"hard_gate_hit": False, "reasons": []},
                dimensions={},
                native={
                    "reward": record.get("reward"),
                    "evaluated": record.get("evaluated"),
                    "termination_reason": record.get("termination_reason"),
                    "duration_seconds": record.get("duration_seconds"),
                    "assertion_count": len(verification_records[key]),
                },
                evidence_refs=evidence,
                evaluator="native",
                model=None,
            )

    run_end = records[-1]
    return recorder.finish(
        finished_at=str(run_end["finished_at"]),
        n_simulations=int(run_end["n_simulations"]),
        n_scored=int(run_end["n_scored"]),
        n_not_evaluated=int(run_end["n_not_evaluated"]),
        n_infra_error=int(run_end["n_infra_error"]),
        n_errors=int(run_end["n_errors"]),
        tokens_by_role=run_end["tokens_by_role"],
        cost_by_role_usd=run_end["cost_by_role_usd"],
        cost_total_usd=run_end.get("cost_total_usd"),
        price_table_version=str(run_end["price_table_version"]),
    )
