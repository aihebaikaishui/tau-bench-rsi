#!/usr/bin/env python
"""M4 批 3 held-out 采集：DEV-REVIEW 20 任务 × 1 trial 真实臂（付费已放行）。

BATCH3_HELDOUT_PLAN.md；同批 1 口径（P4Orchestrator/在线 trace run_id 分文件/
ck per-step+complete/预算闸 cap $5）；新台账 budget_ledger_b3.json。
"""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "upstream" / "tau2-bench" / "src"))

B3 = Path(__file__).resolve().parent          # experiments/m4-gold/batch3
PROBE_DIR = REPO / "experiments" / "m4-p4-probe"
sys.path.insert(0, str(PROBE_DIR))
import run_probe as rp                                # noqa: E402

rp.CAP_USD = 5.0
rp.PROBE_DIR = B3

DEV_REVIEW = ["2", "3", "4", "5", "31", "44", "46", "61", "69", "72",
              "87", "90", "93", "94", "96", "99", "106", "108", "109", "111"]
TRIALS = [0]
GUARD = {"cost_usd": 0.35, "calls": 80, "wall_s": 1200.0}
SEED = 20261124


def main():
    rt = rp._env_prep()
    pf = rp.preflight(rt)
    ledger, pricing = pf["ledger"], pf["pricing"]
    print("[preflight]", json.dumps(pf["preflight"]["codes"]),
          "resume_spent=", pf["preflight"]["ledger_resume_spent"])

    from retail_lab.agents import register_all
    register_all()
    from retail_lab.agents.features import load_feature_config
    frozen_feats = load_feature_config("B4").to_frozen()
    os.environ["RETAIL_LAB_FEATURES"] = json.dumps(
        frozen_feats, ensure_ascii=False, sort_keys=True)
    import retail_lab.judge as judge_mod
    judge_mod.apply_judge_override(args=dict(judge_mod.JUDGE_ARGS_DEFAULT,
                                            max_tokens=1024))
    judge_mod.install_generate_hook()
    judge_mod.set_budget_ledger(ledger, rp.JUDGE_EST)

    import tau2.runner.build as build_mod
    ProbeO = rp.build_probe_orchestrator_class(rt, pricing)
    build_mod.Orchestrator = ProbeO

    from retail_lab.budget import BudgetExceeded
    run_ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") \
        + uuid.uuid4().hex[:4]
    status_path = B3 / "BATCH3_STATUS.json"
    status = {"batch": 3, "ledger_start": round(ledger.spent, 6),
              "cells": [], "tripped": 0}

    for task_id in DEV_REVIEW:
        for trial in TRIALS:
            out_json = B3 / "cells" / f"b4plus-{task_id}-t{trial}.json"
            if out_json.exists():
                print(f"[skip] {task_id}: 已有产物")
                continue
            cell = None  # 批 3 用内联采集（rp.run_cell 是 P4 双臂签名，不适用）
            if cell is None:
                from retail_lab.sim_runtime import CheckpointStore
                from tau2.data_model.simulation import TextRunConfig
                from tau2.runner.build import build_text_orchestrator
                from tau2.runner.simulation import run_simulation
                spent0 = ledger.spent
                t0 = time.perf_counter()
                ck = CheckpointStore(B3 / "ck" / f"{task_id}-t{trial}",
                                     task_id, trial)
                trace_path = B3 / "traces" / f"{run_ts}-b4plus-{task_id}-t{trial}.jsonl"
                os.environ["RETAIL_TRACE_V2_OUT"] = str(trace_path)
                os.environ["RETAIL_TRACE_V2_RUN_ID"] = f"m4c-b3-{run_ts}-{task_id}"
                os.environ["RETAIL_TRACE_V2_EXP_ID"] = "m4-gold-coll-b3"
                os.environ["RETAIL_TRACE_V2_GROUP"] = "B"
                os.environ["RETAIL_TRACE_V2_MODE"] = "experiment"
                os.environ["RETAIL_TRACE_V2_TRIAL"] = str(trial)
                config_sha = rt.sha256_text(json.dumps(
                    {"batch": 3, "task": task_id, "trial": trial, "seed": SEED,
                     "llm_agent": rp.LLM_AGENT, "llm_user": rp.LLM_USER,
                     "features_config_sha256": frozen_feats["config_sha256"],
                     "max_tokens_agent": 4096, "max_tokens_user": 1024,
                     "reasoning_effort": "none", "max_steps": rp.MAX_STEPS},
                    sort_keys=True))
                rp.CURRENT.update({"budget": ledger, "ck": ck,
                                   "config_sha": config_sha,
                                   "cell_cost": 0.0, "cell_calls": 0,
                                   "llm_s": 0.0})
                judge_mod.reset_calls()
                config = TextRunConfig(
                    domain="retail", agent="enhanced", llm_agent=rp.LLM_AGENT,
                    llm_user=rp.LLM_USER,
                    llm_args_agent=rt._agent_llm_args(
                        rp.LLM_AGENT, rp.API_BASE, reasoning_effort="none",
                        max_tokens=4096),
                    llm_args_user=dict(rt._gateway_args(rp.LLM_USER, rp.API_BASE,
                                                        max_tokens=1024)),
                    max_steps=rp.MAX_STEPS, max_errors=rp.MAX_ERRORS,
                    seed=SEED)
                task = rt._load_tasks([task_id])[0]
                orch = build_text_orchestrator(config, task,
                                               seed=SEED + trial)
                run = run_simulation(orch)
                wall = time.perf_counter() - t0
                ck.complete()
                jc = 0.0
                for call in judge_mod.judge_calls():
                    x = rt.message_cost(pricing, "judge",
                                        call.get("prompt_tokens"),
                                        call.get("completion_tokens"))
                    if x is not None:
                        ledger.record(x); jc += x
                cell = {
                    "batch": 3, "task_id": task_id, "trial": trial,
                    "reward": (getattr(run, "reward_info", None)
                               and getattr(run.reward_info, "reward", None)),
                    "termination": str(getattr(run, "termination_reason", None)),
                    "accounting": {
                        "wall_s": round(wall, 4),
                        "llm_traj_s": round(rp.CURRENT["llm_s"], 4),
                        "harness_s": round(max(0.0, wall - rp.CURRENT["llm_s"]), 4)},
                    "cost_usd": round(ledger.spent - spent0, 6),
                    "judge_cost_usd": round(jc, 6),
                    "n_model_calls": rp.CURRENT["cell_calls"],
                    "n_judge_calls": len(judge_mod.judge_calls()),
                    "config_sha256": config_sha, "trace": str(trace_path),
                    "budget_spent_after": round(ledger.spent, 6),
                    "reward_info": (getattr(run, "reward_info", None)
                                    and getattr(run.reward_info, "model_dump", lambda: None)()),
                    "trajectory": [
                        {"role": getattr(m, "role", None),
                         "content": (getattr(m, "content", None) or "")[:160],
                         "tool_calls": [getattr(c, "name", None) for c in
                                        (getattr(m, "tool_calls", None) or [])]}
                        for m in orch.get_trajectory()],
                }
                out_json.parent.mkdir(parents=True, exist_ok=True)
                out_json.write_text(json.dumps(cell, ensure_ascii=False, indent=1))
                os.environ.pop("RETAIL_TRACE_V2_OUT", None)
            status["cells"].append({k: cell[k] for k in
                                    ("task_id", "reward", "cost_usd",
                                     "n_model_calls")})
            print(f"[cell] {task_id}: reward={cell['reward']} "
                  f"cost=${cell['cost_usd']:.4f} calls={cell['n_model_calls']}")
            if (cell["cost_usd"] > GUARD["cost_usd"]
                    or cell["n_model_calls"] > GUARD["calls"]
                    or cell["accounting"]["wall_s"] > GUARD["wall_s"]):
                status["status"] = "PAUSED_GUARD"
                status["guard"] = {"task_id": task_id,
                                   "cost": cell["cost_usd"],
                                   "calls": cell["n_model_calls"],
                                   "wall": cell["accounting"]["wall_s"]}
                status["tripped"] += 1
                status_path.write_text(json.dumps(status, ensure_ascii=False))
                print("[PAUSED_GUARD]", status["guard"])
                return 4
            status_path.write_text(json.dumps(status, ensure_ascii=False))
    status["status"] = "BATCH3_REAL_DONE"
    status["ledger_final_spent"] = round(ledger.spent, 6)
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=1))
    print(f"[BATCH3_REAL_DONE] spent=${ledger.spent:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
