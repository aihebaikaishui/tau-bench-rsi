#!/usr/bin/env python
"""M4 P4-D2 探针 driver（Evaluator 执行；付费——预算 $2.4–3.6、硬上限 $5.0 已批）。

正式链路：build_text_orchestrator（历史 B4 同款 config）+ ProbeOrchestrator
（P4Orchestrator 子类：调用前预算闸 + 逐调用 record 实付 + step 边界 ck）+
run_simulation（官方 Evaluator 出 reward）。

phase baseline：5 任务（101/27/37/57/7）× 双臂（B4 原生 / B4+ 增强全开不配干预）
× 1 trial，任务内背靠背配对（B4 → B4+）。
phase causes：四类根因验证各一次（fork 自 B4+ 终局 ck）+ replay 对账（见后）。

停止条件（沿 M4_P4_DESIGN_EVAL §5/§5b）：单格 $0.35/45 调用/900s 触闸暂停整批；
$5.0 硬停（调用前闸）；累计 2 格触闸即停；infra/judge error 停批；失败格保留。
key 只从环境变量读；不打印。
"""
from __future__ import annotations

import json
import os
import sys
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "upstream" / "tau2-bench" / "src"))

PROBE_DIR = Path(__file__).resolve().parent          # experiments/m4-p4-probe
CAP_USD = 5.0
CALL_EST = 0.02          # 单次模型调用预估（保守 ~3× 历史均值 0.0066）
JUDGE_EST = 0.01
TASKS = ["101", "27", "37", "57", "7"]
TRIAL = 0
SEED = 20261124
LLM_AGENT = "openai/global.moonshotai.kimi-k3"
LLM_USER = "anthropic/zai.glm-5"
API_BASE = "http://127.0.0.1:8787"
MAX_STEPS, MAX_ERRORS = 200, 10


def _env_prep():
    # 网关客户端口令：优先 kare_harness/.env（网关以此值启动，用户 2026-12-04
    # 指定 token 来源为该文件；不打印任何值），DSH secret 兜底。
    key = os.environ.get("DSH_SECRET_KARE_GATEWAY_KEY", "").strip()
    env_file = Path("/Users/ghhe/Projects/my_github/kare_harness/.env")
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("KARE_GATEWAY_KEY="):
                cand = line.split("=", 1)[1].strip().strip('"\'')
                if cand:
                    key = cand      # 网关以 .env 值启动，客户端须同值
                break
    if not key:
        raise SystemExit("缺 KARE_GATEWAY_KEY（.env / DSH secret 均无）")
    os.environ["KARE_GATEWAY_KEY"] = key
    os.environ.setdefault("ANTHROPIC_API_KEY", key)   # c0_driver:356 同款
    import run_trace as rt
    rt._ensure_openai_route_key(LLM_AGENT, LLM_USER, API_BASE)
    return rt


def preflight(rt) -> dict:
    """401/200 探测 + 价表记录 + 台账初始化/续账。探测 200 腿是最小付费调用。"""
    import urllib.request
    import urllib.error
    from retail_lab.budget import BudgetLedger

    ledger_path = PROBE_DIR / "budget_ledger.json"
    ledger = BudgetLedger(CAP_USD, ledger_path=ledger_path)  # 存在则续账
    body = json.dumps({"model": LLM_AGENT, "max_tokens": 8,
                       "messages": [{"role": "user", "content": "ping"}]}
                      ).encode()
    codes = {}
    for tag, key in (("bad", None), ("good", os.environ["KARE_GATEWAY_KEY"])):
        req = urllib.request.Request(
            API_BASE + "/v1/messages", data=body,
            headers={"Content-Type": "application/json"}, method="POST")
        if key:
            req.add_header("Authorization", f"Bearer {key}")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                codes[tag] = r.status
                if tag == "good":
                    resp = json.loads(r.read())
        except urllib.error.HTTPError as e:
            codes[tag] = e.code
    ok = codes.get("bad") == 401 and codes.get("good") == 200
    if not ok:
        raise SystemExit(f"preflight 401/200 失败：{codes}，不发起任何探针调用")
    # 探测腿实付入账（诚实台账）
    u = (resp or {}).get("usage", {})
    probe_cost = (u.get("prompt_tokens", 0) + u.get("completion_tokens", 0)) / 1e6
    ledger.record(probe_cost)   # 探测腿按 K3 全价上界估计（≤$0.0001 量级）
    pricing = rt.load_pricing()
    import hashlib
    pricing_sha = hashlib.sha256(
        (REPO / "configs" / "pricing.yaml").read_bytes()).hexdigest()
    return {"ledger": ledger, "pricing": pricing,
            "preflight": {"codes": codes, "pricing_version": pricing.get("version"),
                           "pricing_sha256": pricing_sha,
                           "probe_leg_est_usd": probe_cost,
                           "ledger_resume_spent": ledger.spent}}


CURRENT: dict = {}


def build_probe_orchestrator_class(rt, pricing):
    from retail_lab.orch_adapter import P4Orchestrator
    from tau2.orchestrator.orchestrator import Role

    class ProbeOrchestrator(P4Orchestrator):
        def __init__(self, *a, **kw):
            super().__init__(*a, ck_store=CURRENT.get("ck"),
                             budget=CURRENT["budget"],
                             call_estimate_usd=CALL_EST,
                             config_sha=CURRENT["config_sha"], **kw)

        def step(self):
            # 用户侧模型调用也要过闸（M80-A1 精神：每次模型调用前检查）
            if CURRENT["budget"] is not None and self.to_role in (
                    Role.AGENT, Role.USER):
                CURRENT["budget"].check_budget(CALL_EST)
            n0 = len(self.trajectory)
            super().step()          # P4：agent 侧闸 + step + ck 存
            if len(self.trajectory) > n0:
                m = self.trajectory[-1]
                usage = rt._usage_of(m)
                role = ("agent" if getattr(m, "role", "") == "assistant"
                        else "user_simulator")
                cost = rt.message_cost(
                    pricing, role, usage["input_tokens"], usage["output_tokens"],
                    cached_input_tokens=usage["cached_input_tokens"],
                    cache_write_input_tokens=usage["cache_write_input_tokens"])
                if cost is not None:
                    CURRENT["budget"].record(cost)
                CURRENT["cell_cost"] += cost or 0.0
                CURRENT["cell_calls"] += 1
                CURRENT["llm_s"] += float(
                    getattr(m, "generation_time_seconds", None) or 0.0)

    return ProbeOrchestrator


def run_cell(rt, ledger, pricing, ProbeO, task_id, arm, frozen_feats):
    from tau2.data_model.simulation import TextRunConfig
    from tau2.runner.build import build_text_orchestrator
    from tau2.runner.simulation import run_simulation
    import retail_lab.judge as judge_mod
    from retail_lab.sim_runtime import CheckpointStore

    spent0 = ledger.spent
    t0 = time.perf_counter()
    ck = None
    if arm == "b4plus":
        ck = CheckpointStore(PROBE_DIR / "ck" / f"{task_id}-b4plus",
                             task_id, TRIAL)
    os.environ.pop("RETAIL_TRACE_V2_OUT", None)
    if arm == "b4plus":
        os.environ["RETAIL_TRACE_V2_OUT"] = str(
            PROBE_DIR / "traces" / f"b4plus-{task_id}-{TRIAL}.jsonl")
        os.environ["RETAIL_TRACE_V2_RUN_ID"] = "p4-probe"
        os.environ["RETAIL_TRACE_V2_EXP_ID"] = "m4-p4-probe"
        os.environ["RETAIL_TRACE_V2_GROUP"] = "B"
        os.environ["RETAIL_TRACE_V2_MODE"] = "experiment"
        os.environ["RETAIL_TRACE_V2_TRIAL"] = str(TRIAL)
    config_sha = rt.sha256_text(json.dumps(
        {"arm": arm, "task": task_id, "trial": TRIAL, "seed": SEED,
         "llm_agent": LLM_AGENT, "llm_user": LLM_USER,
         "features_config_sha256": frozen_feats["config_sha256"],
         "max_tokens_agent": 4096, "max_tokens_user": 1024,
         "reasoning_effort": "none", "max_steps": MAX_STEPS},
        sort_keys=True))
    CURRENT.update({"budget": ledger, "ck": ck, "config_sha": config_sha,
                    "cell_cost": 0.0, "cell_calls": 0, "llm_s": 0.0})
    judge_mod.reset_calls()

    config = TextRunConfig(
        domain="retail", agent="enhanced", llm_agent=LLM_AGENT,
        llm_user=LLM_USER,
        llm_args_agent=rt._agent_llm_args(
            LLM_AGENT, API_BASE, reasoning_effort="none", max_tokens=4096),
        llm_args_user=dict(rt._gateway_args(LLM_USER, API_BASE,
                                           max_tokens=1024)),
        max_steps=MAX_STEPS, max_errors=MAX_ERRORS, seed=SEED)
    tasks = rt._load_tasks([task_id])
    orch = build_text_orchestrator(config, tasks[0], seed=SEED + TRIAL)
    assert isinstance(orch, ProbeO), type(orch)
    run = run_simulation(orch)          # 官方评估（含 judge，task 37 有断言）
    wall = time.perf_counter() - t0
    if ck is not None:
        ck.complete()   # run_simulation 不走 run_p4()：由 driver 收 complete
        # （C0 教训：不收 complete 则 marker 停 pending，防重复计费保护不闭环）

    # judge 记账（run_simulation 内已发生；set_budget_ledger 已在批前挂闸）
    judge_cost = 0.0
    judge_llm_s = 0.0
    for call in judge_mod.judge_calls():
        c = rt.message_cost(pricing, "judge",
                            call.get("prompt_tokens"),
                            call.get("completion_tokens"))
        if c is not None:
            ledger.record(c)
            judge_cost += c
        judge_llm_s += float(call.get("generation_time_seconds") or 0.0)
    cell = {
        "task_id": task_id, "trial": TRIAL, "arm": arm,
        "reward": (getattr(run, "reward_info", None)
                   and getattr(run.reward_info, "reward", None)),
        "termination": str(getattr(run, "termination_reason", None)),
        "accounting": {
            "wall_s": round(wall, 4),
            "llm_traj_s": round(CURRENT["llm_s"], 4),
            "llm_judge_s": round(judge_llm_s, 4),
            "harness_s": round(max(0.0, wall - CURRENT["llm_s"] - judge_llm_s), 4),
            "note": "harness=wall−LLM(轨迹+judge)；user 侧含轨迹内",
        },
        "cost_usd": round(ledger.spent - spent0, 6),
        "judge_cost_usd": round(judge_cost, 6),
        "n_model_calls": CURRENT["cell_calls"],
        "n_judge_calls": len(judge_mod.judge_calls()),
        "config_sha256": config_sha,
        "budget_spent_after": round(ledger.spent, 6),
        "trajectory": [
            {"role": getattr(m, "role", None),
             "content": (getattr(m, "content", None) or "")[:120],
             "tool_calls": [getattr(c, "name", None) for c in
                            (getattr(m, "tool_calls", None) or [])]}
            for m in orch.get_trajectory()],
        "reward_info": (getattr(run, "reward_info", None) and
                        getattr(run.reward_info, "model_dump", lambda: None)()),
    }
    out = PROBE_DIR / "cells" / f"{arm}-{task_id}-{TRIAL}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(cell, ensure_ascii=False, indent=1))
    if arm == "b4plus":
        os.environ.pop("RETAIL_TRACE_V2_OUT", None)
    return cell


def main():
    phase = sys.argv[1] if len(sys.argv) > 1 else "baseline"
    rt = _env_prep()
    pf = preflight(rt)
    ledger, pricing = pf["ledger"], pf["pricing"]
    print("[preflight]", json.dumps(pf["preflight"], ensure_ascii=False))

    from retail_lab.agents import register_all
    register_all()
    from retail_lab.agents.features import load_feature_config
    feats = load_feature_config("B4")
    frozen_feats = feats.to_frozen()
    os.environ["RETAIL_LAB_FEATURES"] = json.dumps(
        frozen_feats, ensure_ascii=False, sort_keys=True)

    import retail_lab.judge as judge_mod
    judge_mod.apply_judge_override(args=dict(judge_mod.JUDGE_ARGS_DEFAULT,
                                             max_tokens=1024))
    judge_mod.install_generate_hook()
    judge_mod.set_budget_ledger(ledger, JUDGE_EST)   # judge 调用前闸

    # 路线 B 接线：build_text_orchestrator 内部构造改为 Probe 子类
    import tau2.runner.build as build_mod
    ProbeO = build_probe_orchestrator_class(rt, pricing)
    build_mod.Orchestrator = ProbeO

    status_path = PROBE_DIR / "PROBE_STATUS.json"
    status = {"phase": phase, "ledger_start_spent": round(ledger.spent, 6),
              "tripped_cells": 0, "cells": []}

    if phase == "baseline":
        from retail_lab.budget import BudgetExceeded
        infra_streak = 0
        for task_id in TASKS:
            for arm in ("b4", "b4plus"):
                out_json = (PROBE_DIR / "cells" /
                            f"{arm}-{task_id}-{TRIAL}.json")
                if out_json.exists():      # 断点续跑：已完成格不重跑（省费）
                    cell = json.loads(out_json.read_text())
                    status["cells"].append(
                        {k: cell[k] for k in ("task_id", "arm", "reward",
                                             "termination", "cost_usd",
                                             "n_model_calls")})
                    print(f"[skip] {arm} {task_id}: 已有产物，跳过")
                    continue
                retried = False
                while True:
                    try:
                        cell = run_cell(rt, ledger, pricing, ProbeO,
                                        task_id, arm, frozen_feats)
                        infra_streak = 0
                        break
                    except BudgetExceeded as e:
                        status["status"] = "HARD_STOP_BUDGET"
                        status["detail"] = str(e)
                        status_path.write_text(json.dumps(status,
                                                   ensure_ascii=False))
                        print("[HARD_STOP]", e)
                        return 2
                    except Exception as e:  # infra/网关错：同格重试一次
                        infra_streak += 1
                        if not retried and infra_streak < 2:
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
                                        ("task_id", "arm", "reward",
                                         "termination", "cost_usd",
                                         "n_model_calls")})
                print(f"[cell] {arm} {task_id}: reward={cell['reward']} "
                      f"term={cell['termination']} "
                      f"wall={cell['accounting']['wall_s']}s "
                      f"harness={cell['accounting']['harness_s']}s "
                      f"cost=${cell['cost_usd']:.4f} "
                      f"calls={cell['n_model_calls']}")
                # 单格 guard：触闸即暂停整批（不自动续）
                # 调用数闸 45→60（Chief 2026-12-04 裁定：b4-27 55 判采样方差、
                # 45 对宽工具面任务余量不足；成本/墙钟两闸维持硬性；
                # 累计 2 格触闸即停继续生效——本裁定前已计 1 次）
                if (cell["cost_usd"] > 0.35 or cell["n_model_calls"] > 60
                        or cell["accounting"]["wall_s"] > 900):
                    status["status"] = "PAUSED_GUARD"
                    status["guard"] = {
                        "task_id": task_id, "arm": arm,
                        "cost": cell["cost_usd"], "calls": cell["n_model_calls"],
                        "wall": cell["accounting"]["wall_s"]}
                    status["tripped_cells"] += 1
                    status_path.write_text(json.dumps(status, ensure_ascii=False))
                    print("[PAUSED_GUARD]", status["guard"])
                    return 4
        status["status"] = "BASELINE_DONE"
        status["ledger_final_spent"] = round(ledger.spent, 6)
        status_path.write_text(json.dumps(status, ensure_ascii=False, indent=1))
        print("[BASELINE_DONE] spent=$%.4f" % ledger.spent)
        return 0

    raise SystemExit(f"未知 phase: {phase}")


if __name__ == "__main__":
    sys.exit(main())
