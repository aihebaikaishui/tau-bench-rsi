#!/usr/bin/env python
"""M4 P4-D2 causes 阶段：四类根因验证各一次 + replay 对账 + ck 恢复校验。

对象：task 27（本次探针唯一真实失败，b4plus 臂有完整 ck 与在线 trace）。
fork 走只读通道（fork-from-complete）；每次 fork 的模型调用过同一台账
（run_sim 调用前闸 + 本脚本事后按新增消息 record 实付）。
真实模型非确定性：④类判据按 DESIGN_EVAL §3 可判定形式（DB sha 一致性、
轨迹断言、主线隔离），不要求输出全等。
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "upstream" / "tau2-bench" / "src"))

PROBE_DIR = Path(__file__).resolve().parent
CALL_EST = 0.02
TASK = "27"
TRIAL = 0

sys.path.insert(0, str(PROBE_DIR))
from run_probe import (LLM_AGENT, LLM_USER, API_BASE, MAX_STEPS,  # noqa: E402
                       MAX_ERRORS, SEED, _env_prep, preflight)

OUT, RESULTS = [], []


def say(tag, ok, detail=""):
    OUT.append(f"{'PASS' if ok else 'FAIL'}  {tag}: {detail}")
    RESULTS.append((tag, ok))


def main():
    rt = _env_prep()
    pf = preflight(rt)
    ledger, pricing = pf["ledger"], pf["pricing"]
    print("[preflight]", json.dumps(pf["preflight"]["codes"]))

    from retail_lab.agents import register_all
    register_all()
    from retail_lab.agents.features import load_feature_config
    frozen_feats = load_feature_config("B4").to_frozen()
    os.environ["RETAIL_LAB_FEATURES"] = json.dumps(
        frozen_feats, ensure_ascii=False, sort_keys=True)
    import retail_lab.judge as judge_mod
    judge_mod.apply_judge_override(args=dict(judge_mod.JUDGE_ARGS_DEFAULT,
                                            max_tokens=1024))

    from retail_lab.agents.interventions import InterventionRegistry
    from retail_lab.db_canon import db_canonical_sha256
    from retail_lab.sim_runtime import (CheckpointStore, fork_run,
                                         replay_db_to_step)

    import tau2.runner.build as build_mod
    from tau2.data_model.simulation import TextRunConfig
    from tau2.user.user_simulator_base import UserState

    ck_root = PROBE_DIR / "ck" / f"{TASK}-b4plus"
    store = CheckpointStore(ck_root, TASK, TRIAL)
    say("C0 主线 ck marker=ckpt_complete", store.phase() == "ckpt_complete",
        f"phase={store.phase()}")
    ck_steps = sorted(int(p.stem.split("-")[1])
                      for p in store.dir.glob("ck-*.json"))
    at_step = ck_steps[len(ck_steps) // 2]      # 中段锚点
    anchor = store.load_at(at_step)
    anchor_msgs = [m["content"] for m in anchor["messages"]]
    ck_files_before = sorted(p.name for p in store.dir.glob("ck-*.json"))
    marker_before = store.phase()

    # 在线 trace 里的工具调用序列（replay 原料）
    trace = [json.loads(l) for l in
             (PROBE_DIR / "traces" / f"b4plus-{TASK}-{TRIAL}.jsonl")
             .read_text().splitlines()]
    tool_log = [{"name": r["tool_name"], "arguments": r["arguments"]}
                for r in trace
                if r["record_kind"] == "tool_event" and r.get("arguments")
                and r.get("selected")]
    final_ck = store.load_at(ck_steps[-1])

    # ④ replay 对账：从 initial DB 重放全序列 → sha == 终局 ck sha
    try:
        replay_sha = replay_db_to_step(tool_log, final_ck["db_sha256"])
        say("R1 replay 从 initial 重放 == 终局 ck sha", True,
            f"{replay_sha[:12]}…（n_tools={len(tool_log)}）")
    except Exception as e:
        say("R1 replay 对账", False, f"{type(e).__name__}: {e}")

    # fresh 构建（fork 的 agent/user 来源；构建本身零调用）
    def build_fresh():
        config = TextRunConfig(
            domain="retail", agent="enhanced", llm_agent=LLM_AGENT,
            llm_user=LLM_USER,
            llm_args_agent=rt._agent_llm_args(
                LLM_AGENT, API_BASE, reasoning_effort="none",
                max_tokens=4096),
            llm_args_user=dict(rt._gateway_args(LLM_USER, API_BASE,
                                                max_tokens=1024)),
            max_steps=MAX_STEPS, max_errors=MAX_ERRORS, seed=SEED)
        task = rt._load_tasks([TASK])[0]
        from tau2.orchestrator.orchestrator import Orchestrator
        build_mod.Orchestrator = Orchestrator   # 原生构建（不再挂 ck/账）
        from tau2.runner.build import build_text_orchestrator
        return build_text_orchestrator(config, task, seed=SEED + TRIAL)

    class UserSimAdapter:
        """run_sim 的 dict 状态 → 真 UserState 模型（真实 user sim 续跑）。"""

        def __init__(self, real_user):
            self.real = real_user

        def generate_next_message(self, incoming, state):
            if isinstance(state, dict):
                state = UserState.model_validate(state)
            return self.real.generate_next_message(incoming, state)

    def do_fork(name, ivs):
        fresh = build_fresh()
        reg = InterventionRegistry({"task_id": TASK,
                                    "interventions": ivs}) if ivs else None
        t0 = time.perf_counter()
        res = fork_run(ck_root, TASK, TRIAL, at_step,
                       agent_factory=lambda: fresh.agent,
                       user_sim=UserSimAdapter(fresh.user),
                       max_steps=MAX_STEPS,
                       registry=reg,
                       budget=ledger, call_estimate_usd=CALL_EST)
        wall = time.perf_counter() - t0
        # 事后入账：fork 新增消息的实付（run_sim 不入账，driver 职责）
        anchor_len = len(anchor_msgs)
        msgs = list(res["state"].messages)
        cost = 0.0
        for m in msgs[anchor_len:]:
            usage = rt._usage_of(m)
            role = ("agent" if getattr(m, "role", "") == "assistant"
                    else "user_simulator")
            c = rt.message_cost(pricing, role, usage["input_tokens"],
                                usage["output_tokens"],
                                cached_input_tokens=usage["cached_input_tokens"],
                                cache_write_input_tokens=(
                                    usage["cache_write_input_tokens"]))
            if c is not None:
                cost += c
        if cost:
            ledger.record(cost)
        print(f"[fork {name}] wall={wall:.1f}s cost=${cost:.4f} "
              f"fork_at={at_step} isolation_ok="
              f"{sorted(p.name for p in store.dir.glob('ck-*.json')) == ck_files_before}")
        return res, cost

    # ② 无干预 fork：前缀重放 + 主线隔离（真实模型，终局不要求全等）
    base_fork, base_cost = do_fork("prefix-replay", [])
    fork_prefix = [getattr(m, "content", None)
                   for m in base_fork["state"].messages[:len(anchor_msgs)]]
    say("K2 无干预 fork：前缀与锚点逐条一致",
        fork_prefix == anchor_msgs,
        f"n={len(anchor_msgs)}")
    say("K2b 主线隔离：ck 文件集与 marker 不变",
        sorted(p.name for p in store.dir.glob("ck-*.json")) == ck_files_before
        and store.phase() == marker_before, "fork_readonly 零写回")

    # ① Oracle Context 注入
    inj_text = "ORACLE-P4: the exchange was already issued on #W6390527"
    inj_fork, _ = do_fork("oracle", [
        {"step": at_step + 1, "kind": "context_inject", "text": inj_text}])
    say("K1 Oracle 注入进轨迹且前缀一致",
        any(inj_text in (getattr(m, "content", "") or "")
            for m in inj_fork["state"].messages)
        and [getattr(m, "content", None)
             for m in inj_fork["state"].messages[:len(anchor_msgs)]]
        == anchor_msgs, "注入在、前缀一致")

    # ③ 工具结果替换（通配 + once，门禁③收紧口径）
    fake_result = "EVAL-P4-FAKE-TOOL-RESULT: refund already issued"
    tr_fork, _ = do_fork("tool-replace", [
        {"step": at_step + 1, "kind": "tool_result_replace",
         "call_id": "*", "once": True, "content": fake_result}])
    say("K3 工具替换进 fork 轨迹（首次匹配，once 消费）",
        any(fake_result in (getattr(m, "content", "") or "")
            for m in tr_fork["state"].messages),
        "替换内容在 fork 轨迹")
    say("K3b 主线 trace 无替换内容",
        not any(fake_result in json.dumps(r)
                for r in trace), "主线在线 trace 未受影响")

    # ④ 模型替换（剧本替换：确定性预置输出）
    mr_text = "EVAL-P4-MODEL-REPLACED-OUTPUT"
    mr_fork, _ = do_fork("model-replace", [
        {"step": at_step + 1, "kind": "model_replace", "response": mr_text}])
    say("K4 模型替换输出进 fork 轨迹",
        any(getattr(m, "content", "") == mr_text
            for m in mr_fork["state"].messages), "预置输出在")
    say("K4b 主线轨迹无替换输出",
        not any(getattr(m, "content", "") == mr_text
                for m in [SimpleNamespace(**m) for m in final_ck["messages"]]),
        "主线无")

    summary = {
        "phase": "causes", "task": TASK, "at_step": at_step,
        "fork_costs_usd": {"prefix_replay": round(base_cost, 6)},
        "budget_spent_after": round(ledger.spent, 6),
        "results": {tag: ok for tag, ok in RESULTS},
        "output": OUT,
    }
    (PROBE_DIR / "CAUSES_SUMMARY.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1))
    print("\n".join(OUT))
    n_fail = sum(1 for _, ok in RESULTS if not ok)
    print(f"\n== {len(RESULTS)} checks, {n_fail} FAIL == "
          f"ledger=${ledger.spent:.4f}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    import sys as _s
    from types import SimpleNamespace  # noqa: E402
    _s.exit(main())
