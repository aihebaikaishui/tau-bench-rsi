"""M3.1 G5：check_trace_completeness 判据脚本的单测（正向 + 篡改负向）。

只用 TraceV2Recorder 本地构造记录，零付费、不读任何真实产物。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from check_trace_completeness import check  # noqa: E402

from retail_lab.trace_v2 import TraceV2Recorder  # noqa: E402


def _make_records() -> list[dict]:
    r = TraceV2Recorder(
        run_id="unit-run", exp_id="unit", group="dry-run", mode="experiment",
        data_source="unit", created_at="2026-12-04T00:00:00+00:00",
        upstream_commit="0" * 40, upstream_version="unit", task_split="unit",
        task_ids=["3"], seed=0, num_trials=1, max_steps=2,
        frozen_sha256="", source_run_id="unit",
    )
    ctx = r.context(task_id="3", trial=0, context_id="3-0-ctx",
                    system_prompt_sha256="a" * 64, history_sha256="b" * 64)
    call = r.model_call(
        task_id="3", trial=0, call_id="3-0-mc-1", actor="agent",
        model="m", provider="p", messages_sha256="c" * 64,
        response_sha256="d" * 64, usage={"input_tokens": 1}, cost_usd=0.0,
        latency_ms=1, context=ctx)
    tcall = r.tool_event(
        task_id="3", trial=0, call_id="tc-1", tool_name="get_order",
        selected="get_order", arguments={"order_id": "x"},
        evidence_refs=r.refs(call))
    r.tool_event(
        task_id="3", trial=0, call_id="tc-1", tool_name="get_order",
        result={"content": "ok"}, evidence_refs=r.refs(tcall))
    env_i = r.environment(task_id="3", trial=0, environment_id="i-3-0",
                          phase="initial", db_sha256=None, db=None)
    env_f = r.environment(task_id="3", trial=0, environment_id="f-3-0",
                          phase="final", db_sha256=None, db=None)
    ver = r.verification(
        task_id="3", trial=0, verification_id="3-0-v1", object="nl_assertion",
        dimension="native", verdict="PASS", evidence_refs=r.refs(call))
    r.correction(
        task_id="3", trial=0, correction_id="3-0-c1",
        before_sha256="e" * 64, after_sha256="f" * 64,
        evidence_refs=r.refs(ver))
    r.evaluation(
        task_id="3", trial=0, case_label="Good", gate={}, dimensions={},
        native={"reward": 1.0}, evidence_refs=r.refs(env_i, env_f, ver))
    out = r.finish(finished_at="t", n_simulations=1, n_scored=1,
                   n_not_evaluated=0, n_infra_error=0, n_errors=0,
                   tokens_by_role={}, cost_by_role_usd={},
                   cost_total_usd=0.0, price_table_version="unit")
    return out


def _report(lines, n_bad):
    return "\n".join(lines), n_bad


def test_positive_full_coverage():
    lines, n_bad = check(_make_records(), v1_path=None)
    text, n_bad = _report(lines, n_bad)
    assert n_bad == 0
    assert not any(l.startswith(("GAP", "INCONSISTENT")) for l in lines)
    for c in "①②③④⑤⑥⑦":
        assert c in text  # 七类判据全数执行


def test_negative_duplicate_call_id():
    recs = _make_records()
    dup = dict(next(r for r in recs if r["record_kind"] == "model_call"))
    dup["record_sha256"] = dup["record_sha256"] + "x"
    lines, n_bad = check([dup] + recs, v1_path=None)
    text, _ = _report(lines, n_bad)
    assert n_bad >= 1
    assert "call_id 撞键" in text


def test_negative_unresolved_evidence_ref():
    recs = _make_records()
    for r in recs:
        if r["record_kind"] == "evaluation":
            r["evidence_refs"] = [{"record_sha256": "nope" * 16,
                                   "record_kind": "environment",
                                   "locator": {}}]
    lines, n_bad = check(recs, v1_path=None)
    text, _ = _report(lines, n_bad)
    assert n_bad >= 1
    assert "unresolved" in text


def test_negative_db_sha_mismatch():
    from retail_lab.mcp_bridge.server import db_canonical_sha256  # noqa: PLC0415

    recs = _make_records()
    db = {"users": {}, "orders": {}, "products": {}, "carts": {}}
    for r in recs:
        if r["record_kind"] == "environment" and r["phase"] == "final":
            r["db"] = db
            r["db_sha256"] = db_canonical_sha256(db)  # 先写对
    next(r for r in recs if r["record_kind"] == "environment"
         and r["phase"] == "final")["db"]["orders"]["o1"] = {"tampered": True}  # 篡改 db 但 sha 不变
    lines, n_bad = check(recs, v1_path=None)
    text, _ = _report(lines, n_bad)
    assert n_bad >= 1
    assert "sha 不符" in text
