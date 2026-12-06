#!/usr/bin/env python
"""M4-1 批 1：B4+ 新鲜轨迹采集（DEV-DEV 10 任务 × 3 trial = 30 格，付费已批）。

依据：experiments/m4-gold/COLLECTION_PREFLIGHT.md（Chief 2026-12-05/06 过目批准）。
复用 P4 探针机件（run_probe.py）+ 批 1 差异：
- 批内硬上限 $8.0（调用前闸）；单格 guard $0.35/80 调用/1200s 触闸暂停整批；
- trace 文件按 run_id 分文件（b4plus-101 教训：重跑不 append）；
- ck 按 (task,trial) 目录；run_simulation 后收 ck.complete()（C0 教训）；
- 断点续跑：已有 cell JSON 跳过（台账续账防重计费）。
"""
from __future__ import annotations

import json
import os
import sys
import time
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "upstream" / "tau2-bench" / "src"))

COLL_DIR = Path(__file__).resolve().parent          # experiments/m4-gold/collection
# 注：初版误用 parents[1]（指到 m4-gold），批 1 产物实际落在 m4-gold/ 根目录，
# 跑完后统一搬入 collection/（数据有效、仅目录层级差一级，见批 1 报告）。
PROBE_DIR = REPO / "experiments" / "m4-p4-probe"
sys.path.insert(0, str(PROBE_DIR))

import run_probe as rp                              # noqa: E402  复用 P4 机件

rp.CAP_USD = 8.0                                    # 批 1 硬上限（调用前闸）
rp.PROBE_DIR = COLL_DIR                             # 台账/ck/trace/cells 根目录

DEV_DEV = ["7", "27", "57", "76", "82", "0", "24", "43", "67", "101"]
TRIALS = [0, 1, 2]
BATCH_GUARD = {"cost_usd": 0.35, "calls": 80, "wall_s": 1200.0}


def run_cell_collector(task_id: str, trial: int, ledger, pricing, ProbeO,
                       frozen_feats, rt, run_ts: str):
    """单格采集：正式链路 + B4+ 全开（在线 trace 按 run_id 分文件 + ck + 分账）。"""
    from retail_lab.sim_runtime import CheckpointStore
    from tau2.data_model.simulation import TextRunConfig
    from tau2.runner.build import build_text_orchestrator
    from tau2.runner.simulation import run_simulation
    import retail_lab.judge as judge_mod

    spent0 = ledger.spent
    t0 = time.perf_counter()
    ck = CheckpointStore(COLL_DIR / "ck" / f"{task_id}-t{trial}", task_id, trial)
    trace_path = (COLL_DIR / "traces"
                  / f"{run_ts}-b4plus-{task_id}-t{trial}.jsonl")
    os.environ["RETAIL_TRACE_V2_OUT"] = str(trace_path)
    os.environ["RETAIL_TRACE_V2_RUN_ID"] = f"m4c-b1-{run_ts}-{task_id}-t{trial}"
    os.environ["RETAIL_TRACE_V2_EXP_ID"] = "m4-gold-coll-b1"
    os.environ["RETAIL_TRACE_V2_GROUP"] = "B"
    os.environ["RETAIL_TRACE_V2_MODE"] = "experiment"
    os.environ["RETAIL_TRACE_V2_TRIAL"] = str(trial)
    config_sha = rt.sha256_text(json.dumps(
        {"batch": 1, "task": task_id, "trial": trial, "seed": rp.SEED,
         "llm_agent": rp.LLM_AGENT, "llm_user": rp.LLM_USER,
         "features_config_sha256": frozen_feats["config_sha256"],
         "max_tokens_agent": 4096, "max_tokens_user": 1024,
         "reasoning_effort": "none", "max_steps": rp.MAX_STEPS},
        sort_keys=True))
    rp.CURRENT.update({"budget": ledger, "ck": ck, "config_sha": config_sha,
                       "cell_cost": 0.0, "cell_calls": 0, "llm_s": 0.0})
    judge_mod.reset_calls()

    config = TextRunConfig(
        domain="retail", agent="enhanced", llm_agent=rp.LLM_AGENT,
        llm_user=rp.LLM_USER,
        llm_args_agent=rt._agent_llm_args(
            rp.LLM_AGENT, rp.API_BASE, reasoning_effort="none", max_tokens=4096),
        llm_args_user=dict(rt._gateway_args(rp.LLM_USER, rp.API_BASE,
                                           max_tokens=1024)),
        max_steps=rp.MAX_STEPS, max_errors=rp.MAX_ERRORS, seed=rp.SEED)
    task = rt._load_tasks([task_id])[0]
    orch = build_text_orchestrator(config, task, seed=rp.SEED + trial)
    assert isinstance(orch, ProbeO), type(orch)
    run = run_simulation(orch)
    wall = time.perf_counter() - t0
    ck.complete()                       # C0 教训：run_simulation 不走 run_p4()

    judge_cost = 0.0
    for call in judge_mod.judge_calls():
        c = rt.message_cost(pricing, "judge", call.get("prompt_tokens"),
                            call.get("completion_tokens"))
        if c is not None:
            ledger.record(c)
            judge_cost += c
    cell = {
        "batch": 1, "task_id": task_id, "trial": trial,
        "reward": (getattr(run, "reward_info", None)
                   and getattr(run.reward_info, "reward", None)),
        "termination": str(getattr(run, "termination_reason", None)),
        "accounting": {
            "wall_s": round(wall, 4),
            "llm_traj_s": round(rp.CURRENT["llm_s"], 4),
            "harness_s": round(max(0.0, wall - rp.CURRENT["llm_s"]), 4)},
        "cost_usd": round(ledger.spent - spent0, 6),
        "judge_cost_usd": round(judge_cost, 6),
        "n_model_calls": rp.CURRENT["cell_calls"],
        "n_judge_calls": len(judge_mod.judge_calls()),
        "config_sha256": config_sha, "trace": str(trace_path),
        "budget_spent_after": round(ledger.spent, 6),
        "reward_info": (getattr(run, "reward_info", None)
                        and getattr(run.reward_info, "model_dump", lambda: None)()),
        "trajectory": [
            {"role": getattr(m, "role", None),
             "content": (getattr(m, "content", None) or "")[:120],
             "tool_calls": [getattr(c, "name", None) for c in
                            (getattr(m, "tool_calls", None) or [])]}
            for m in orch.get_trajectory()],
    }
    out = COLL_DIR / "cells" / f"b4plus-{task_id}-t{trial}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(cell, ensure_ascii=False, indent=1))
    os.environ.pop("RETAIL_TRACE_V2_OUT", None)
    return cell


def main():
    rt = rp._env_prep()
    pf = rp.preflight(rt)
    ledger, pricing = pf["ledger"], pf["pricing"]
    print("[preflight]", json.dumps(pf["preflight"], ensure_ascii=False))
    if pf["preflight"]["pricing_sha256"] != \
            "144e3ce3238664e9eb4414dd43b53f164b8decea08d04b6151e09dc4319c901f":
        print("[WARN] 价表 sha 与 P4 冻结版不一致——按 preflight 第 2 步记录后继续")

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
    status_path = COLL_DIR / "BATCH1_STATUS.json"
    status = {"batch": 1, "ledger_start": round(ledger.spent, 6),
              "tripped": 0, "cells": []}

    for trial in TRIALS:
        for task_id in DEV_DEV:
            out_json = COLL_DIR / "cells" / f"b4plus-{task_id}-t{trial}.json"
            if out_json.exists():
                cell = json.loads(out_json.read_text())
                status["cells"].append({k: cell[k] for k in
                                        ("task_id", "trial", "reward",
                                         "cost_usd", "n_model_calls")})
                print(f"[skip] t{trial} {task_id}: 已有产物")
                continue
            retried = False
            while True:
                try:
                    cell = run_cell_collector(task_id, trial, ledger, pricing,
                                              ProbeO, frozen_feats, rt, run_ts)
                    break
                except BudgetExceeded as e:
                    status["status"] = "HARD_STOP_BUDGET"
                    status["detail"] = str(e)
                    status_path.write_text(json.dumps(status,
                                               ensure_ascii=False))
                    print("[HARD_STOP]", e)
                    return 2
                except Exception as e:
                    if not retried:
                        retried = True
                        print(f"[infra] {type(e).__name__}: {e} —— 同格重试一次")
                        continue
                    status["status"] = "ABORT_INFRA"
                    status["detail"] = f"{type(e).__name__}: {e}"
                    status["tb"] = traceback.format_exc()[-2000:]
                    status_path.write_text(json.dumps(status,
                                               ensure_ascii=False))
                    print("[ABORT]", status["detail"])
                    return 3
            status["cells"].append({k: cell[k] for k in
                                    ("task_id", "trial", "reward",
                                     "cost_usd", "n_model_calls")})
            print(f"[cell] t{trial} {task_id}: reward={cell['reward']} "
                  f"term={cell['termination']} wall={cell['accounting']['wall_s']}s "
                  f"cost=${cell['cost_usd']:.4f} calls={cell['n_model_calls']}")
            if (cell["cost_usd"] > BATCH_GUARD["cost_usd"]
                    or cell["n_model_calls"] > BATCH_GUARD["calls"]
                    or cell["accounting"]["wall_s"] > BATCH_GUARD["wall_s"]):
                status["status"] = "PAUSED_GUARD"
                status["guard"] = {"task_id": task_id, "trial": trial,
                                   "cost": cell["cost_usd"],
                                   "calls": cell["n_model_calls"],
                                   "wall": cell["accounting"]["wall_s"]}
                status["tripped"] += 1
                status_path.write_text(json.dumps(status, ensure_ascii=False))
                print("[PAUSED_GUARD]", status["guard"])
                return 4
    status["status"] = "BATCH1_DONE"
    status["ledger_final_spent"] = round(ledger.spent, 6)
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=1))
    print(f"[BATCH1_DONE] spent=${ledger.spent:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
