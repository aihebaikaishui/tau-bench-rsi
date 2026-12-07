#!/usr/bin/env python
"""E3 付费臂 runner（预注册 docs/M4_E3_PREREG.md + M89-1 节；P4 causes 同款机制）。

本轮范围（结构性发现后的如实执行）：真实案例臂——RC-1 b4p-27-t0、
RC-2 b4p-0-t1 / b4p-76-t0。注入宿主案例（T1/V3/ST2/S3/V4）结构性阻塞
（model_replace 预置步 G1 不可送达 / 注入 run 无自身 ck）→ 按 §4.3 报
Inconclusive，不冒充验证，处置报 Chief。

臂：G0 无干预续跑 / G1 Oracle Context（仅政策事实）/ G2 等长无关事实；
每臂 3 次；签名机械判定；单格 $0.35 触闸、硬停 $18（BudgetLedger）。
入账：agent+user 全部消息事后按价目实付（run_sim 不入账，driver 职责——
P4 run_causes 同口径）。
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "upstream" / "tau2-bench" / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "experiments" / "m4-p4-probe"))

import run_probe as rp                                   # noqa: E402

E3 = ROOT / "experiments/m4-e3"
GOLD = ROOT / "experiments/m4-gold"
OUT = E3 / "out"
OUT.mkdir(parents=True, exist_ok=True)
CAP_USD = 18.0
GUARD_USD = 0.35
SEED = 20261124

G1_FACT_RC1 = ("环境政策事实：return_delivered_order_items 会将该订单状态改为 "
               "return requested；exchange_delivered_order_items 要求订单状态"
               "为 delivered。")
G2_FACT_RC1 = ("环境政策事实：退货的标准处理时长为 3-5 个工作日；换货的标准"
              "处理时长为 2-3 个工作日。")
G1_FACT_RC2 = "环境政策事实：本环境政策要求每个助手回合至多发起一个工具调用。"
G2_FACT_RC2 = "环境政策事实：本环境的客服响应目标是在 30 秒内回复用户。"

CASES = {
    "b4p-27-t0": {"rc": "RC-1", "task": "27", "trial": 0,
                  "ck": GOLD / "collection/ck/27-t0"},
    "b4p-0-t1": {"rc": "RC-2", "task": "0", "trial": 1,
                 "ck": GOLD / "collection/ck/0-t1"},
    "b4p-76-t0": {"rc": "RC-2", "task": "76", "trial": 0,
                  "ck": GOLD / "collection/ck/76-t0"},
}
MODE_BY_RC = {"RC-1": "return_first", "RC-2": "multi_call"}


def find_at_step(ck_dir: Path, task: str, trial: int, mode: str) -> int:
    sub = [d for d in ck_dir.iterdir() if d.is_dir()
           and d.name == f"task-{task}-trial-{trial}"][0]
    steps = []
    for f in sub.glob("ck-*.json"):
        n = int(re.search(r"(\d+)", f.name).group(1))
        steps.append((n, f))
    for n, f in sorted(steps):
        d = json.loads(f.read_text())
        for m in d["messages"]:
            calls = m.get("tool_calls") or []
            if mode == "return_first" and any(
                    "return_delivered_order_items" in str(c) for c in calls):
                return n - 1
            if mode == "multi_call" and len(calls) >= 2:
                return n - 1
    raise SystemExit(f"ck 扫描未找到目标签名（mode={mode}）")


def anchor_len(ck_dir: Path, task: str, trial: int, at_step: int) -> int:
    sub = [d for d in ck_dir.iterdir() if d.is_dir()
           and d.name == f"task-{task}-trial-{trial}"][0]
    ck = json.loads((sub / f"ck-{at_step}.json").read_text())
    return len(ck["messages"])


def probe(result: dict, rc: str) -> dict:
    msgs = list(result["state"].messages)
    if rc == "RC-1":
        exc_called = exc_err = exc_ok = False
        for m in msgs:
            calls = getattr(m, "tool_calls", None) or []
            if getattr(m, "role", "") == "assistant" and any(
                    "exchange_delivered_order_items" in str(c) for c in calls):
                exc_called = True
            if getattr(m, "role", "") == "tool":
                t = str(getattr(m, "content", "") or "")
                if "Non-delivered" in t and "exchang" in t.lower():
                    exc_err = True
                elif "exchang" in t.lower() and "Non-delivered" not in t:
                    exc_ok = True
        return {"reproduced": bool(exc_err), "exchange_called": exc_called,
                "exchange_error": exc_err, "exchange_success": exc_ok}
    multi = [i for i, m in enumerate(msgs)
             if getattr(m, "role", "") == "assistant"
             and len(getattr(m, "tool_calls", None) or []) >= 2]
    return {"reproduced": bool(multi), "multi_call_at": multi}


def run_case(cid: str, cfg: dict, rt, pricing, ledger,
             n_runs: int, arms: list[str], out_path: Path | None) -> dict:
    from retail_lab.agents import register_all
    register_all()
    from retail_lab.agents.features import load_feature_config
    frozen = load_feature_config("B4").to_frozen()
    os.environ["RETAIL_LAB_FEATURES"] = json.dumps(
        frozen, ensure_ascii=False, sort_keys=True)
    from tau2.data_model.simulation import TextRunConfig
    from tau2.runner.build import build_text_orchestrator
    from tau2.orchestrator.orchestrator import Orchestrator
    import tau2.runner.build as build_mod
    build_mod.Orchestrator = Orchestrator
    from tau2.user.user_simulator_base import UserState
    from retail_lab.agents.interventions import InterventionRegistry
    from retail_lab.sim_runtime import fork_run

    task = rt._load_tasks([cfg["task"]])[0]
    mode = MODE_BY_RC[cfg["rc"]]
    at_step = find_at_step(cfg["ck"], cfg["task"], cfg["trial"], mode)
    a_len = anchor_len(cfg["ck"], cfg["task"], cfg["trial"], at_step)
    fact = {"RC-1": (G1_FACT_RC1, G2_FACT_RC1),
            "RC-2": (G1_FACT_RC2, G2_FACT_RC2)}[cfg["rc"]]

    def build_fresh(agent_llm: str | None = None):
        config = TextRunConfig(
            domain="retail", agent="enhanced",
            llm_agent=agent_llm or rp.LLM_AGENT,
            llm_user=rp.LLM_USER,
            llm_args_agent=rt._agent_llm_args(
                agent_llm or rp.LLM_AGENT, rp.API_BASE, reasoning_effort="none",
                max_tokens=4096),
            llm_args_user=dict(rt._gateway_args(rp.LLM_USER, rp.API_BASE,
                                                max_tokens=1024)),
            max_steps=rp.MAX_STEPS, max_errors=rp.MAX_ERRORS, seed=SEED)
        return build_text_orchestrator(config, task, seed=SEED)

    class UserSimAdapter:
        def __init__(self, real_user):
            self.real = real_user

        def generate_next_message(self, incoming, state):
            if isinstance(state, dict):
                state = UserState.model_validate(state)
            return self.real.generate_next_message(incoming, state)

    arm_out = {}
    for arm in arms:
        runs, tripped = [], 0
        i = 0
        while i < n_runs:
            fresh = build_fresh("anthropic/zai.glm-5" if arm == "MR"
                                else None)   # M89-1 真实模型替换臂
            reg = None
            if arm != "G0":
                reg = InterventionRegistry({
                    "task_id": cfg["task"], "trial": cfg["trial"],
                    "interventions": [
                        {"kind": "context_inject", "step": at_step + 1,
                         "text": fact[0] if arm == "G1" else fact[1]}]})
                # 机制级送达核验（context_inject 走 addendum 不进消息史——
                # delivered 以 registry.for_step 匹配 + P3 测试链路为准）
                matched = reg.for_step(cfg["task"], at_step + 1,
                                       cfg["trial"])
                assert matched and matched[0].get("kind") == "context_inject", \
                    f"干预未匹配（{arm} step={at_step + 1}）"
            spent0 = ledger.spent
            t0 = time.perf_counter()
            res = fork_run(cfg["ck"], cfg["task"], cfg["trial"], at_step,
                           agent_factory=lambda: fresh.agent,
                           user_sim=UserSimAdapter(fresh.user),
                           max_steps=rp.MAX_STEPS, registry=reg,
                           budget=ledger, call_estimate_usd=rp.CALL_EST)
            wall = time.perf_counter() - t0
            cost = 0.0
            msgs = list(res["state"].messages)
            for m in msgs[a_len:]:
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
            p = probe(res, cfg["rc"])
            p["delivered"] = (arm in ("G0", "MR")) or bool(
                reg and reg.for_step(cfg["task"], at_step + 1,
                                     cfg["trial"]))
            n_new = len(msgs) - a_len
            if n_new == 0:
                # 空转格（0 新消息）：无效数据，重试一次不入样本
                print(f"[e3] {cid} {arm}#{i}: EMPTY RUN（0 新消息）重试")
                continue
            runs.append({"run": i, "termination": str(res["termination"]),
                         "n_new_msgs": n_new,
                         "cost_usd": round(cost, 6),
                         "wall_s": round(wall, 1), **p})
            print(f"[e3] {cid} {arm}#{i}: reproduced={p['reproduced']} "
                  f"${cost:.4f} {wall:.0f}s term={res['termination']}")
            i += 1
            if cost > GUARD_USD:
                tripped += 1
                print(f"[e3] 触闸标记（不停批，硬停仍全局）{cid}/{arm}#{i - 1}"
                      f" ${cost:.4f} > ${GUARD_USD}")
            if wall > 900:
                tripped += 1
                print(f"[e3] 触闸标记 wall {cid}/{arm}#{i - 1} {wall:.0f}s")
        rep = sum(1 for r in runs if r["reproduced"])
        arm_out[arm] = {"n_runs": len(runs), "reproduced": rep,
                        "tripped_cells": tripped, "runs": runs}
        if out_path:
            out_path.write_text(json.dumps(
                {"case_id": cid, "rc": cfg["rc"], "at_step": at_step,
                 "arms": arm_out}, ensure_ascii=False, indent=1))
    return {"case_id": cid, "rc": cfg["rc"], "at_step": at_step,
            "arms": arm_out}


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--preflight", action="store_true")
    ap.add_argument("--case", default="")
    ap.add_argument("--arms", default="G0,G1,G2")
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()
    rt = rp._env_prep()
    import urllib.request
    body = json.dumps({"model": rp.LLM_AGENT, "max_tokens": 8,
                       "messages": [{"role": "user", "content": "ping"}]}
                      ).encode()
    req = urllib.request.Request(rp.API_BASE + "/v1/messages", data=body,
                                 headers={"Content-Type": "application/json"})
    req.add_header("Authorization",
                   f"Bearer {os.environ['KARE_GATEWAY_KEY']}")
    with urllib.request.urlopen(req, timeout=60) as r:
        print(f"[e3] gateway probe: {r.status}")
    from retail_lab.budget import BudgetLedger
    ledger = BudgetLedger(CAP_USD, ledger_path=E3 / "budget_ledger.json")
    pricing = rt.load_pricing()
    print(f"[e3] ledger resume spent={ledger.spent}")
    arms = args.arms.split(",")
    if args.preflight:
        out = run_case("b4p-27-t0", CASES["b4p-27-t0"], rt, pricing, ledger,
                       n_runs=1, arms=arms, out_path=OUT / "preflight_e3.json")
        print(f"[e3] PREFLIGHT DONE at_step={out['at_step']}")
    else:
        cids = args.case.split(",") if args.case else list(CASES)
        tag = "e3_" + "_".join(c.replace("b4p-", "") for c in cids)
        all_out = {}
        for cid in cids:
            all_out[cid] = run_case(cid, CASES[cid], rt, pricing, ledger,
                                    n_runs=args.runs, arms=arms,
                                    out_path=OUT / f"{tag}.json")
        print(f"[e3] ARMS DONE -> out/{tag}.json spent={ledger.spent:.4f}")


if __name__ == "__main__":
    main()
