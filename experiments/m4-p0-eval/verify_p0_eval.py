#!/usr/bin/env python
"""M4 P0 Evaluator 独立验收（零付费，monkeypatch 假模型/本地，不污染正式产物）。

独立于 Dev 的 tests/test_m4_p0_online_trace.py：自建场景（task 77、双工具调用、
独立 usage/成本/延迟值），逐项验收 B1 P0 交付（7fb1975）：
  A. 在线/离线共有字段一致性（usage/cost/model/provider/tool arguments/result）
  B. 全字段 diff——找 Dev 差异表四项之外可能的漏项
  C. 新判据篡改样例（orphan/前向引用/dup verification_id/v1↔v2 locator 不齐）
  D. 真实 trace 回归（m2-5-b4-rollout --from-v1）
  E. db 锚独立复算 + DB 篡改检出
  F. prompt sha 独立复算（双 system 拼接）
  G. flag 关=零工件 + features 事件逐字节等价（B0，无干预）
输出逐项 PASS/FAIL；本脚本不修改任何正式产物。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "upstream" / "tau2-bench" / "src"))

import retail_lab.agents as agents_mod  # noqa: E402
from retail_lab.agents.features import load_feature_config  # noqa: E402
from retail_lab.agents.online_trace import get_emitter  # noqa: E402
from retail_lab.mcp_bridge.server import db_canonical_sha256  # noqa: E402
from retail_lab.trace_v2 import TraceV2Recorder, export_from_v1  # noqa: E402

from check_trace_completeness import check  # noqa: E402
from tau2.data_model.message import (  # noqa: E402
    AssistantMessage, ToolCall, ToolMessage, UserMessage,
)

POLICY = (REPO / "upstream/tau2-bench/data/tau2/domains/retail/policy.md").read_text()
OUT = []          # 收集输出行
RESULTS = []      # (编号, 结论)


def say(tag, ok, detail=""):
    OUT.append(f"{'PASS' if ok else 'FAIL'}  {tag}: {detail}")
    RESULTS.append((tag, ok))


MY_DB = {"users": {"u9": {"user_id": "u9", "name": "eval"}},
         "orders": {"OID42": {"status": "delivered"}},
         "products": {}, "carts": {}}


class _Tools(list):
    def __init__(self, names):
        super().__init__(SimpleNamespace(name=n) for n in names)
        self.db = SimpleNamespace(model_dump=lambda: json.loads(json.dumps(MY_DB)))


def fake_generate(**kw):
    """独立场景：第 1 轮双工具调用，第 2 轮文本回复。"""
    msgs = kw["messages"]
    if not any(getattr(m, "tool_calls", None) for m in msgs):
        tcs = [
            ToolCall(id="tc-a", name="find_user_id_by_email",
                     arguments={"email": "eval@example.com"}, requestor="assistant"),
            ToolCall(id="tc-b", name="get_order_details",
                     arguments={"order_id": "OID42"}, requestor="assistant"),
        ]
        return AssistantMessage(role="assistant", content="", tool_calls=tcs,
                                usage={"prompt_tokens": 111, "completion_tokens": 7},
                                generation_time_seconds=0.42, cost=0.00123)
    return AssistantMessage(role="assistant", content="Replacement created.",
                            usage={"prompt_tokens": 222, "completion_tokens": 5},
                            generation_time_seconds=0.31, cost=0.00210)


def make_agent():
    import retail_lab.agents as am
    am.generate = fake_generate  # monkeypatch（脚本内等价）
    return agents_mod.EnhancedLLMAgent(
        tools=_Tools(["find_user_id_by_email", "get_order_details"]),
        domain_policy=POLICY, llm="fake/evalmodel",
        llm_args={"max_tokens": 64}, feature_config=load_feature_config("B0"),
        task=SimpleNamespace(id="77"))


# ---------------- 在线产出（场景 S） ----------------
def run_online(tmp: Path):
    import os
    os.environ["RETAIL_TRACE_V2_OUT"] = str(tmp / "online.jsonl")
    os.environ["RETAIL_TRACE_V2_RUN_ID"] = "p0-eval-77"
    os.environ["RETAIL_TRACE_V2_TRIAL"] = "0"
    agent = make_agent()
    state = agent.get_init_state()
    agent.generate_next_message(
        UserMessage.text("My order OID42 arrived damaged, I want a replacement."),
        state)
    from tau2.data_model.message import MultiToolMessage
    agent.generate_next_message(
        MultiToolMessage(role="tool", tool_messages=[
            ToolMessage(id="tc-a", role="tool", content='{"user_id": "u9"}'),
            ToolMessage(id="tc-b", role="tool", content='{"status": "delivered"}'),
        ]), state)
    return [json.loads(l) for l in
            (tmp / "online.jsonl").read_text().splitlines()]


# ---------------- 离线导出（同一消息序列的 v1 记录） ----------------
def v1_records():
    meta = {"record_kind": "run_meta", "schema_version": "m0-4/1",
            "run_id": "eval-p0-77", "exp_id": "p0-eval", "group": "B",
            "mode": "experiment", "data_source": "upstream",
            "created_at": "2026-12-04T00:00:00Z", "upstream_commit": "0" * 40,
            "upstream_version": "", "task_split": "retail_50",
            "task_ids": ["77"], "seed": 777, "num_trials": 1, "max_steps": 20,
            "frozen_sha256": ""}
    m = lambda **kw: {"record_kind": "message", "task_id": "77", "trial": 0, **kw}
    a1 = m(turn_idx=0, role="assistant", actor="agent", content="",
           tool_calls=[{"id": "tc-a", "name": "find_user_id_by_email",
                        "arguments": {"email": "eval@example.com"}},
                       {"id": "tc-b", "name": "get_order_details",
                        "arguments": {"order_id": "OID42"}}],
           tool_call_id=None, execution_status=None,
           usage={"prompt_tokens": 111, "completion_tokens": 7},
           usage_raw=None, cost_usd=0.00123, generation_time_seconds=0.42)
    u1 = m(turn_idx=1, role="user", actor="user_simulator",
           content="My order OID42 arrived damaged, I want a replacement.",
           tool_calls=None, tool_call_id=None, execution_status=None,
           usage=None, usage_raw=None, cost_usd=None,
           generation_time_seconds=None)
    t1 = m(turn_idx=2, role="tool", actor="environment",
           content='{"user_id": "u9"}', tool_calls=None, tool_call_id="tc-a",
           execution_status="executed", usage=None, usage_raw=None,
           cost_usd=None, generation_time_seconds=None)
    t2 = m(turn_idx=3, role="tool", actor="environment",
           content='{"status": "delivered"}', tool_calls=None,
           tool_call_id="tc-b", execution_status="executed", usage=None,
           usage_raw=None, cost_usd=None, generation_time_seconds=None)
    a2 = m(turn_idx=4, role="assistant", actor="agent",
           content="Replacement created.", tool_calls=None, tool_call_id=None,
           execution_status=None, usage={"prompt_tokens": 222,
                                         "completion_tokens": 5},
           usage_raw=None, cost_usd=0.0021, generation_time_seconds=0.31)
    db = json.loads(json.dumps(MY_DB))
    snap = {"record_kind": "db_snapshot", "task_id": "77", "trial": 0,
            "phase": "final", "db": db,
            "db_sha256": db_canonical_sha256(db),
            "upstream_db_hash": None, "db_normalization": "canonical"}
    rw = {"record_kind": "reward", "task_id": "77", "trial": 0,
          "reward": 0.0, "evaluated": True, "seed": 777,
          "termination_reason": "max_steps", "duration_seconds": 4.2,
          "reward_basis": "env", "env_assertions": [], "action_checks": [],
          "communicate_checks": [], "db_check": None,
          "nl_assertion_count": 0, "agent_usage": None, "user_cost_usd": 0.0,
          "agent_cost_usd": 0.00333, "upstream_agent_cost_usd": None,
          "upstream_user_cost_usd": None}
    return [meta, u1, a1, t1, t2, a2, snap, rw,
            {"record_kind": "run_end", "finished_at": "2026-12-04T00:01:00Z",
             "n_simulations": 1, "n_scored": 1, "n_not_evaluated": 0,
             "n_infra_error": 0, "n_errors": 0, "tokens_by_role": {},
             "cost_by_role_usd": {}, "cost_total_usd": 0.00333,
             "price_table_version": "p0-eval"}]


FROZEN = {"frozen": {"agent": {"model": "fake/evalmodel"},
                     "user_simulator": {"model": "fake/evalmodel"},
                     "judges": {"nl_assertions": {"model": "fake/evalmodel"}}}}


def canonical(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, default=str)


def main():
    tmp = Path("/tmp/p0-eval"); import shutil
    shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)

    # ---- A+B: 在线/离线一致性与全字段 diff ----
    online = run_online(tmp)
    offline = export_from_v1(v1_records(), FROZEN)
    omc = [r for r in online if r["record_kind"] == "model_call"]
    fmc = [r for r in offline if r["record_kind"] == "model_call"
           and r.get("actor") == "agent"]
    same_usage = [om["usage"] == fm["usage"] for om, fm in zip(omc, fmc)]
    same_cost = [om.get("cost_usd") == fm.get("cost_usd") for om, fm in zip(omc, fmc)]
    same_model = [(om["model"], om["provider"]) == (fm["model"], fm["provider"])
                  for om, fm in zip(omc, fmc)]
    say("A1 model_call usage 一致", len(omc) == 2 and all(same_usage),
        f"n={len(omc)} pairs={same_usage}")
    say("A2 model_call cost 一致", all(same_cost), f"{same_cost}")
    say("A3 model/provider 一致", all(same_model),
        f"online={[(r['model'], r['provider']) for r in omc]}")
    ote_c = [r for r in online if r["record_kind"] == "tool_event"
             and r.get("arguments")]
    fte_c = [r for r in offline if r["record_kind"] == "tool_event"
             and r.get("arguments")]
    say("A4 tool call 侧 arguments/tool_name 逐项一致",
        len(ote_c) == 2 and len(fte_c) == 2 and all(
            canonical(o["arguments"]) == canonical(f["arguments"])
            and o["tool_name"] == f["tool_name"]
            for o, f in zip(ote_c, fte_c)),
        f"online={[r['tool_name'] for r in ote_c]} offline={[r['tool_name'] for r in fte_c]}")
    ote_r = [r for r in online if r["record_kind"] == "tool_event"
             and r.get("result")]
    fte_r = [r for r in offline if r["record_kind"] == "tool_event"
             and r.get("result")]
    say("A5 tool result 侧 call_id/content 一致",
        len(ote_r) == 2 and all(o["call_id"] == f["call_id"]
                                and o["result"]["content"] == f["result"]["content"]
                                for o, f in zip(ote_r, fte_r)),
        f"ids={[r['call_id'] for r in ote_r]} vs {[r['call_id'] for r in fte_r]}")

    diffs = {}
    for i, (om, fm) in enumerate(zip(omc, fmc)):
        keys = set(om) | set(fm)
        d = {k: (om.get(k), fm.get(k)) for k in sorted(keys)
             if canonical(om.get(k)) != canonical(fm.get(k))
             and k not in ("record_sha256", "call_id", "context_ref",
                           "evidence_refs")}
        diffs[f"mc[{i}]"] = d
    OUT.append("B 全字段 diff（model_call，排除 sha/call_id/context_ref/refs）："
               + json.dumps(diffs, ensure_ascii=False, default=str))
    te_diffs = {}
    for i, (o, f) in enumerate(zip(ote_r, fte_r)):
        keys = set(o) | set(f)
        d = {k: (o.get(k), f.get(k)) for k in sorted(keys)
             if canonical(o.get(k)) != canonical(f.get(k))
             and k not in ("record_sha256", "evidence_refs")}
        te_diffs[f"te_r[{i}]"] = d
    OUT.append("B 全字段 diff（tool_event result 侧）："
               + json.dumps(te_diffs, ensure_ascii=False, default=str))

    # ---- C: 新判据篡改样例 ----
    base = [json.loads(json.dumps(r)) for r in offline]
    # C1 orphan result
    rec = TraceV2Recorder(run_id="t", exp_id="t", group="B", mode="experiment",
                          data_source="t", created_at="", upstream_commit="0" * 40,
                          upstream_version="", task_split="", task_ids=["77"],
                          seed=None, num_trials=1, max_steps=0,
                          frozen_sha256="", source_run_id="t")
    orphan = rec.tool_event(task_id="77", trial=0, call_id="tc-zz",
                             tool_name="unknown", candidates=[], selected=None,
                             arguments=None, result={"content": "orphan"})
    _, n_bad = check(base + [orphan], None)
    say("C1 orphan result 判 INCONSISTENT", n_bad == 1, f"n_bad={n_bad}")
    # C2 前向引用：evaluation 引用其后才出现的记录
    base2 = [json.loads(json.dumps(r)) for r in offline]
    ev_idx = next(i for i, r in enumerate(base2)
                  if r["record_kind"] == "evaluation")
    fwd = rec.environment(task_id="77", trial=0, environment_id="fwd",
                          phase="final", db_sha256="deadbeef")
    base2[ev_idx]["evidence_refs"] = (base2[ev_idx].get("evidence_refs") or []) + [
        {"record_sha256": fwd["record_sha256"],
         "record_kind": "environment", "locator": {}}]
    _, n_bad = check(base2 + [fwd], None)
    say("C2 前向引用判 INCONSISTENT", n_bad >= 1, f"n_bad={n_bad}")
    # C3 dup verification_id
    base3 = [json.loads(json.dumps(r)) for r in offline]
    v1r = rec.verification(task_id="77", trial=0, verification_id="77-0-0",
                           object="assertion", dimension="env",
                           verdict="pass", evidence_refs=[])
    v2r = json.loads(json.dumps(v1r))
    _, n_bad = check(base3 + [v1r, v2r], None)
    say("C3 dup verification_id 判 INCONSISTENT", n_bad >= 1, f"n_bad={n_bad}")
    # C4 v1↔v2 locator 不齐：v1 有 assertion_eval、v2 无对应 verification
    v1r_local = v1_records()
    v1r_local.append({"record_kind": "assertion_eval", "task_id": "77",
                      "trial": 0, "assertion_index": 0, "call_id": "j1",
                      "result": "pass"})
    v1path = tmp / "v1m.jsonl"
    v1path.write_text("\n".join(json.dumps(r) for r in v1r_local))
    _, n_bad = check(offline, v1path)
    say("C4 v1↔v2 locator 不齐判 INCONSISTENT", n_bad >= 1, f"n_bad={n_bad}")

    # ---- D: 真实 trace 回归 ----
    from subprocess import run as _run
    p = _run([".venv/bin/python", "scripts/check_trace_completeness.py",
              "experiments/m2-5-b4-rollout/trace.jsonl", "--from-v1"],
             capture_output=True, text=True, cwd=REPO)
    lines = p.stdout.strip().splitlines()
    n_pass = sum(1 for l in lines if l.startswith("PASS"))
    n_gap = sum(1 for l in lines if l.startswith("GAP"))
    n_inc = sum(1 for l in lines if l.startswith("INCONSISTENT"))
    say("D 真实 trace 回归 10 PASS/3 GAP/0 INCONSISTENT",
        (n_pass, n_gap, n_inc) == (10, 3, 0),
        f"实得 {n_pass}/{n_gap}/{n_inc} rc={p.returncode}")

    # ---- E: db 锚独立复算 + 篡改检出 ----
    anchors = [r for r in online if r["record_kind"] == "environment"]
    want = db_canonical_sha256(MY_DB)
    say("E1 在线锚 sha==live 复算", bool(anchors) and all(
        r["db_sha256"] == want for r in anchors),
        f"n={len(anchors)} want={want[:12]}…")
    tampered = json.loads(json.dumps(MY_DB))
    tampered["orders"]["OID42"]["status"] = "cancelled"
    say("E2 DB 篡改可检出（sha 漂移）",
        db_canonical_sha256(tampered) != want,
        f"{db_canonical_sha256(tampered)[:12]}… != {want[:12]}…")

    # ---- F: prompt sha 独立复算（双 system 拼接） ----
    from retail_lab.trace_v2 import sha256_text
    sysmsgs = [SimpleNamespace(content="You are a retail agent."),
               SimpleNamespace(content="Follow the policy strictly.")]
    em = get_emitter("77")
    ctx = em.emit_context(sysmsgs, [SimpleNamespace(role="user", content="hi")])
    say("F prompt sha 双 system 拼接复算一致",
        ctx["system_prompt_sha256"] == sha256_text(
            "You are a retail agent." + "Follow the policy strictly."),
        f"{ctx['system_prompt_sha256'][:12]}…")

    # ---- G: flag 关=零工件 + 事件逐字节等价 ----
    import os
    for k in ("RETAIL_TRACE_V2_OUT", "RETAIL_TRACE_V2_RUN_ID"):
        os.environ.pop(k, None)
    gtmp = tmp / "flagoff"; gtmp.mkdir()
    a = make_agent(); st = a.get_init_state()
    o1, _ = a.generate_next_message(UserMessage.text("flag off probe"), st)
    say("G1 flag 关零磁盘工件", list(gtmp.iterdir()) == [] and get_emitter("77") is None,
        f"files={list(gtmp.iterdir())}")
    os.environ["RETAIL_TRACE_V2_OUT"] = str(gtmp / "v2.jsonl")
    b = make_agent(); st2 = b.get_init_state()
    o2, _ = b.generate_next_message(UserMessage.text("flag off probe"), st2)
    say("G2 features 事件逐字节等价（只开 trace 不开干预）",
        canonical(o1.raw_data["retail_lab_features"])
        == canonical(o2.raw_data["retail_lab_features"]),
        "B0 事件等价")

    print("\n".join(OUT))
    n_fail = sum(1 for _, ok in RESULTS if not ok)
    print(f"\n== {len(RESULTS)} checks, {n_fail} FAIL ==")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
