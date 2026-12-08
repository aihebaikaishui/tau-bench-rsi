#!/usr/bin/env python
"""EVL A 池自然失败采集 runner（Chief 放行 v2，2026-12-09）。

- 配置=批 3 同款（B4+ frozen features、kimi-k3.1 agent/GLM-5 user、
  seed=20261124+trial、guard $0.35/80 calls/1200s）；
- trial 隔离：A 池用 trial ≥10（批 1 用 0–2、批 2 宿主 3–9，防轨迹重复）；
- 任务级停点：每任务自然失败 ≥2 格即停该任务（配置项）；
- 逐格记账：EVL 独立预算台账 experiments/evl-gold/budget_ledger.json
  （分用途=agent 执行；网关计量异常沿用实测外推+metering 注记）；
- 产物：cells/apool-<task>-t<trial>.json + ck/ + traces/（EVL 新账本，不动 M4 工件）。
用法：
  run_apool.py --cells 27:10,27:11,0:10,0:11,76:10     # preflight 5 格
  run_apool.py --auto                                   # 全量（6 任务×trial 10..17 停点制）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "upstream" / "tau2-bench" / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "experiments" / "m4-p4-probe"))

import run_probe as rp                                    # noqa: E402

EV = ROOT / "experiments/evl-gold"
CELLS, CK, TR = EV / "cells", EV / "ck", EV / "traces"
for d in (CELLS, CK, TR):
    d.mkdir(parents=True, exist_ok=True)
GUARD = {"cost_usd": 0.35, "calls": 80, "wall_s": 1200.0}
CAP_USD = 10.0          # A 池本批硬停（$5–8 预估上浮 25%）
SEED = 20261124
TARGET_FAILS_PER_TASK = 2
AUTO_TASKS = ["27", "0", "76", "101", "82", "93"]


def gateway_probe() -> None:
    import urllib.request
    body = json.dumps({"model": rp.LLM_AGENT, "max_tokens": 8,
                       "messages": [{"role": "user", "content": "ping"}]}
                      ).encode()
    req = urllib.request.Request(rp.API_BASE + "/v1/messages", data=body,
                                 headers={"Content-Type": "application/json"})
    req.add_header("Authorization",
                   f"Bearer {os.environ['KARE_GATEWAY_KEY']}")
    with urllib.request.urlopen(req, timeout=60) as r:
        print(f"[evl] gateway probe: {r.status}")


def run_cell(rt, pricing, ledger, task_id: str, trial: int,
             stop_state: dict, args_force: bool = False) -> dict | None:
    out_json = CELLS / f"apool-{task_id}-t{trial}.json"
    if out_json.exists():
        print(f"[evl] skip {task_id}:{trial} 已有产物")
        return json.loads(out_json.read_text())
    if (not args_force) and stop_state.get(task_id, 0) >= TARGET_FAILS_PER_TASK:
        print(f"[evl] skip {task_id}: 停点已到（≥{TARGET_FAILS_PER_TASK} 失败）")
        return None
    from retail_lab.agents import register_all
    register_all()
    from retail_lab.agents.features import load_feature_config
    frozen = load_feature_config("B4").to_frozen()
    os.environ["RETAIL_LAB_FEATURES"] = json.dumps(
        frozen, ensure_ascii=False, sort_keys=True)
    # NL 断言 judge 重路由（M4 批 1/3 同款）：官方 evaluator 的 NL 断言
    # 默认走公网 gpt-5.4（无网关 base → 401 事故 2026-12-09 实证）——
    # judge 钩子把 DEFAULT_LLM_NL_ASSERTIONS 覆盖为网关 GLM（同口径可复算）
    import retail_lab.judge as judge_mod
    judge_mod.apply_judge_override(args=dict(
        judge_mod.JUDGE_ARGS_DEFAULT, max_tokens=1024))
    judge_mod.install_generate_hook()
    judge_mod.set_budget_ledger(ledger, 0.01)
    from tau2.data_model.simulation import TextRunConfig
    from tau2.runner.build import build_text_orchestrator
    from tau2.runner.simulation import run_simulation
    from retail_lab.sim_runtime import CheckpointStore
    run_ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") \
        + uuid.uuid4().hex[:4]
    ck = CheckpointStore(CK / f"{task_id}-t{trial}", task_id, trial)
    trace_path = TR / f"{run_ts}-apool-{task_id}-t{trial}.jsonl"
    os.environ["RETAIL_TRACE_V2_OUT"] = str(trace_path)
    os.environ["RETAIL_TRACE_V2_RUN_ID"] = f"evl-apool-{run_ts}-{task_id}-{trial}"
    os.environ["RETAIL_TRACE_V2_EXP_ID"] = "evl-gold-apool"
    os.environ["RETAIL_TRACE_V2_GROUP"] = "A-pool"
    os.environ["RETAIL_TRACE_V2_MODE"] = "experiment"
    os.environ["RETAIL_TRACE_V2_TRIAL"] = str(trial)
    rp.CURRENT.update({"budget": ledger, "ck": ck, "config_sha": "evl-apool-v1",
                       "cell_cost": 0.0, "cell_calls": 0, "llm_s": 0.0})
    spent0 = ledger.spent
    t0 = time.perf_counter()
    config = TextRunConfig(
        domain="retail", agent="enhanced", llm_agent=rp.LLM_AGENT,
        llm_user=rp.LLM_USER,
        llm_args_agent=rt._agent_llm_args(
            rp.LLM_AGENT, rp.API_BASE, reasoning_effort="none",
            max_tokens=4096),
        llm_args_user=dict(rt._gateway_args(rp.LLM_USER, rp.API_BASE,
                                            max_tokens=1024)),
        max_steps=rp.MAX_STEPS, max_errors=rp.MAX_ERRORS,
        seed=SEED + trial)
    task = rt._load_tasks([task_id])[0]
    ProbeO = rp.build_probe_orchestrator_class(rt, pricing)
    import tau2.runner.build as build_mod
    build_mod.Orchestrator = ProbeO
    orch = build_text_orchestrator(config, task, seed=SEED + trial)
    run = run_simulation(orch)
    wall = time.perf_counter() - t0
    ck.complete()
    cost = rp.CURRENT["cell_cost"]
    reward = (getattr(run, "reward_info", None)
              and getattr(run.reward_info, "reward", None))
    cell = {
        "pool": "A", "task_id": task_id, "trial": trial,
        "reward": reward,
        "natural_failure": reward is not None and float(reward) == 0.0,
        "termination": str(getattr(run, "termination_reason", None)),
        "accounting": {"wall_s": round(wall, 4),
                       "llm_traj_s": round(rp.CURRENT["llm_s"], 4),
                       "harness_s": round(max(0.0, wall - rp.CURRENT["llm_s"]), 4)},
        "cost_usd": round(cost, 6), "n_model_calls": rp.CURRENT["cell_calls"],
        "trace": str(trace_path),
        "budget_spent_after": round(ledger.spent, 6), "seed": SEED + trial,
    }
    out_json.write_text(json.dumps(cell, ensure_ascii=False, indent=1))
    os.environ.pop("RETAIL_TRACE_V2_OUT", None)
    if cell["natural_failure"]:
        stop_state[task_id] = stop_state.get(task_id, 0) + 1
    print(f"[evl] cell {task_id}:{trial} reward={reward} "
          f"cost=${cost:.4f} calls={cell['n_model_calls']} "
          f"fails_so_far={stop_state.get(task_id, 0)}")
    if (cost > GUARD["cost_usd"] or cell["n_model_calls"] > GUARD["calls"]
            or wall > GUARD["wall_s"]):
        print(f"[evl] GUARD 触闸 {task_id}:{trial}（标记记录，不停批——"
              f"沿 C 组 guard 语义）")
    if ledger.spent > CAP_USD:
        raise SystemExit(f"[evl] A 池硬停 ${ledger.spent:.4f} > ${CAP_USD}")
    return cell


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default="")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    rt = rp._env_prep()
    gateway_probe()
    from retail_lab.budget import BudgetLedger
    ledger = BudgetLedger(CAP_USD, ledger_path=EV / "budget_ledger.json")
    pricing = rt.load_pricing()
    print(f"[evl] ledger resume spent={ledger.spent} cap={CAP_USD}")
    stop_state: dict = {}
    # 已有产物的失败计数恢复
    for f in CELLS.glob("apool-*.json"):
        c = json.loads(f.read_text())
        if c.get("natural_failure"):
            stop_state[c["task_id"]] = stop_state.get(c["task_id"], 0) + 1
    if args.cells:
        pairs = [(p.split(":")[0], int(p.split(":")[1]))
                 for p in args.cells.split(",")]
    else:
        pairs = []
        for t in AUTO_TASKS:
            for trial in range(18, 26):
                if stop_state.get(t, 0) >= TARGET_FAILS_PER_TASK:
                    break
                pairs.append((t, trial))
    results = []
    for t, tr in pairs:
        c = run_cell(rt, pricing, ledger, t, tr, stop_state, args.force)
        if c:
            results.append(c)
    nf = sum(1 for c in results if c.get("natural_failure"))
    print(f"[evl] BATCH DONE: cells={len(results)} natural_failures={nf} "
          f"spent=${ledger.spent:.4f} stop_state={stop_state}")


if __name__ == "__main__":
    main()
