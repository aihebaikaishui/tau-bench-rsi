"""M1-7 Trace v2 recorder / export / 校验单测（零费用）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from retail_lab import trace as trace_mod  # noqa: E402
from retail_lab.trace_v2 import TraceV2Recorder, evidence_ref, export_from_v1  # noqa: E402

SMOKE_A4 = ROOT / "experiments" / "m1-smoke-a4"


def _sha(label: str) -> str:
    return trace_mod.sha256_text(label)


def build_synthetic() -> tuple[list[dict], dict]:
    """1 task × 1 trial，七类记录各至少一条，返回 (records, refs)。"""
    recorder = TraceV2Recorder(
        run_id="synthetic-v2",
        exp_id="synthetic",
        group="A",
        created_at="2026-11-26T00:00:00Z",
        upstream_commit="768f3d8",
        upstream_version="2.0.0",
        task_split="dev",
        task_ids=["3"],
        seed=20261124,
        num_trials=1,
        max_steps=10,
        frozen_sha256=_sha("frozen"),
    )
    ctx = recorder.context(
        task_id="3",
        trial=0,
        context_id="ctx",
        system_prompt_sha256=_sha("system"),
        history_sha256=_sha("history"),
    )
    model = recorder.model_call(
        task_id="3",
        trial=0,
        call_id="agent-1",
        actor="agent",
        model="global.moonshotai.kimi-k3",
        provider="bedrock",
        messages_sha256=_sha("messages"),
        response_sha256=_sha("response"),
        response_content_sha256=_sha("content"),
        usage={"input_tokens": 10, "output_tokens": 2},
        cost_usd=0.001,
        gateway={"x-kare-wire-sha256": "wire"},
        reasoning_sha256=_sha("reasoning"),
        reasoning_chars=12,
        context=ctx,
    )
    tool = recorder.tool_event(
        task_id="3",
        trial=0,
        call_id="call-1",
        tool_name="get_order",
        candidates=["get_order"],
        selected="get_order",
        schema_sha256=_sha("schema"),
        arguments={"order_id": "1"},
        result={"status": "ok"},
        evidence_refs=recorder.refs(model),
    )
    env = recorder.environment(
        task_id="3",
        trial=0,
        environment_id="env",
        phase="initial",
        db_sha256=_sha("db"),
        db={"orders": {}},
    )
    verification = recorder.verification(
        task_id="3",
        trial=0,
        verification_id="v1",
        object="db",
        dimension="D1",
        verdict="PASS",
        score=1.0,
        confidence=0.9,
        evidence_refs=recorder.refs(env),
    )
    recorder.correction(
        task_id="3",
        trial=0,
        correction_id="c1",
        before_sha256=_sha("before"),
        after_sha256=_sha("after"),
        reason="self-check",
        evidence_refs=recorder.refs(verification),
    )
    recorder.evaluation(
        task_id="3",
        trial=0,
        case_label="Good",
        gate={"hard_gate_hit": False, "reasons": []},
        dimensions={
            "D1": {
                "verdict": "PASS",
                "score": 1.0,
                "severity": None,
                "confidence": 0.9,
                "evidence_refs": [evidence_ref(verification)],
            }
        },
        native={"reward": 1.0},
        evidence_refs=[evidence_ref(verification)],
    )
    records = recorder.finish(
        finished_at="2026-11-26T00:01:00Z",
        n_simulations=1,
        n_scored=1,
        n_not_evaluated=0,
        n_infra_error=0,
        n_errors=0,
        tokens_by_role={"agent": {"input_tokens": 10, "output_tokens": 2}},
        cost_by_role_usd={"agent": 0.001, "user_simulator": 0.0, "judge": 0.0},
        cost_total_usd=0.001,
        price_table_version="2026-11-26.4",
    )
    return records, {"tool": tool, "verification": verification}


def _rehash(record: dict) -> dict:
    record.pop("record_sha256", None)
    record["record_sha256"] = trace_mod.compute_record_sha256(record)
    return record


def test_v2_recorder_covers_all_kinds_and_validates(tmp_path):
    records, refs = build_synthetic()
    kinds = {record["record_kind"] for record in records}
    for kind in (
        "model_call",
        "context",
        "tool_event",
        "environment",
        "verification",
        "correction",
        "evaluation",
    ):
        assert kind in kinds
    assert records[0]["schema_version"] == trace_mod.TRACE_V2_SCHEMA_VERSION
    summary = trace_mod.validate_records(records)
    assert summary["n_records"] == len(records)

    path = tmp_path / "trace_v2.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(trace_mod.canonical_json(record) + "\n")
    assert trace_mod.validate_trace(path)["schema_version"] == trace_mod.TRACE_V2_SCHEMA_VERSION


def test_tampered_v2_record_fails_hash_check():
    records, _ = build_synthetic()
    target = next(r for r in records if r["record_kind"] == "tool_event")
    target["tool_name"] = "tampered"
    # 先让 run 级 trace_sha 自洽，确保失败原因落在单条 record_sha256
    records[0]["trace_sha256"] = trace_mod.compute_trace_sha256(records)
    with pytest.raises(trace_mod.TraceValidationError) as err:
        trace_mod.validate_records(records)
    assert err.value.code == "E-V15"


def test_reasoning_text_is_rejected():
    records, _ = build_synthetic()
    target = next(r for r in records if r["record_kind"] == "model_call")
    target["reasoning_text"] = "完整思维链不应落盘"
    # 先重算 record_sha256，确保失败原因是「含推理正文」而不是 hash 不符
    _rehash(target)
    records[0]["trace_sha256"] = trace_mod.compute_trace_sha256(records)
    with pytest.raises(trace_mod.TraceValidationError) as err:
        trace_mod.validate_records(records)
    assert err.value.code == "E-V16"


def test_evidence_ref_must_be_backward():
    records, _ = build_synthetic()
    context = next(r for r in records if r["record_kind"] == "context")
    evaluation = next(r for r in records if r["record_kind"] == "evaluation")
    # context 引用更晚生成的 evaluation：后向引用约束必须拒绝
    context["evidence_refs"] = [evidence_ref(evaluation)]
    _rehash(context)
    records[0]["trace_sha256"] = trace_mod.compute_trace_sha256(records)
    with pytest.raises(trace_mod.TraceValidationError) as err:
        trace_mod.validate_records(records)
    assert err.value.code == "E-V15"


def test_missing_environment_breaks_coverage():
    records, _ = build_synthetic()
    records = [
        record
        for record in records
        if not (record["record_kind"] == "environment")
    ]
    # environment 被删后，verification 对它的引用也要清掉，否则先触发 E-V15
    verification = next(r for r in records if r["record_kind"] == "verification")
    verification["evidence_refs"] = []
    _rehash(verification)
    new_ref = evidence_ref(verification)
    correction = next(r for r in records if r["record_kind"] == "correction")
    correction["evidence_refs"] = [new_ref]
    _rehash(correction)
    evaluation = next(r for r in records if r["record_kind"] == "evaluation")
    evaluation["evidence_refs"] = [new_ref]
    evaluation["dimensions"]["D1"]["evidence_refs"] = [new_ref]
    _rehash(evaluation)
    records[0]["trace_sha256"] = trace_mod.compute_trace_sha256(records)
    with pytest.raises(trace_mod.TraceValidationError) as err:
        trace_mod.validate_records(records)
    assert err.value.code == "E-V17"


def test_old_smoke_a4_trace_still_reads():
    summary = trace_mod.validate_trace(SMOKE_A4 / "trace.jsonl", SMOKE_A4 / "frozen.json")
    assert summary["n_records"] == 34
    assert "schema_version" not in summary


def test_export_smoke_a4_to_v2_validates():
    v1 = trace_mod.load_trace(SMOKE_A4 / "trace.jsonl")
    frozen = json.loads((SMOKE_A4 / "frozen.json").read_text(encoding="utf-8"))
    v2 = export_from_v1(v1, frozen)
    summary = trace_mod.validate_records(v2)
    assert summary["schema_version"] == trace_mod.TRACE_V2_SCHEMA_VERSION
    kinds = {record["record_kind"] for record in v2}
    assert {"context", "model_call", "tool_event", "environment", "verification", "evaluation"} <= kinds
    # MAJOR-1：v1 的 tool_calls 是扁平结构，不能再落成 unknown/null
    tool_events = [record for record in v2 if record["record_kind"] == "tool_event"]
    assert tool_events and all(record["tool_name"] != "unknown" for record in tool_events)
    assert any(record["arguments"] is not None for record in tool_events)
    assert any(record["result"] is not None for record in tool_events)
    # MAJOR-2：model/provider 从 frozen 的 role 映射取，不能写死 unknown
    calls = [record for record in v2 if record["record_kind"] == "model_call"]
    assert all(record["model"] != "unknown" for record in calls)
    assert all(record["provider"] != "unknown" for record in calls)
    # MAJOR-3：evaluation 的证据链要落到 environment + verification
    evaluation = next(record for record in v2 if record["record_kind"] == "evaluation")
    ref_kinds = {ref["record_kind"] for ref in evaluation["evidence_refs"]}
    assert {"environment", "verification"} <= ref_kinds


def test_export_reward_only_task_without_verification_validates():
    """a1 的 task 99 只有 DB reward、没有 NL assertion：v1 合法，v2 导出不能 E-V17。"""
    source = ROOT / "experiments" / "m1-smoke-a1"
    v1 = trace_mod.load_trace(source / "trace.jsonl")
    frozen = json.loads((source / "frozen.json").read_text(encoding="utf-8"))
    v2 = export_from_v1(v1, frozen)
    summary = trace_mod.validate_records(v2)
    assert summary["schema_version"] == trace_mod.TRACE_V2_SCHEMA_VERSION
    reward_only = [
        record
        for record in v2
        if record["record_kind"] == "evaluation"
        and record["native"].get("assertion_count") == 0
    ]
    assert reward_only, "a1 应至少有一个无 NL assertion 的 trial"
    for record in reward_only:
        assert record["evidence_refs"], "reward-only 的 evaluation 仍须指向 environment"
    # v1 里没有可观察的纠正事件，correction 允许缺省，但 schema 支持
    assert "correction" in trace_mod.V2_RECORD_KINDS
