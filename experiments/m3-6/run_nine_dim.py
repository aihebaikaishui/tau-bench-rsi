#!/usr/bin/env python
"""M3-6 C 组九维 runner：devreg46 × 1 trial，DSH runtime，trace.jsonl 落盘。

Chief 派单（2026-11-29 08:08）：M3-6 = C 组九维，46 条 devreg46（Dev30+Reg16，
与 B4 九维同集同序，FROZEN）rollout 1 trial + 之后 nine_dim judge。

口径：
- 复用 m3-5 run_group.run_cell（同一 DSH runtime、C1 core 50bf8d1、K3/none/4096、
  GLM-5/1024/low、seed 20261124、MAX_STEPS 200、双前缀归一化、MCP preflight）；
- trial 只跑 0（与 B4 devreg rollout 46×1 同构）；
- 任务源 data/splits/retail50/devreg46.json（FROZEN，Test/Holdout 交集 0）；
- guard：单格 $0.45/40 calls/600s（Chief 08:08 指令沿用）；批硬停 $10.2；
- 触闸记 0 继续（Chief 01:53 口径）、累计 5 格暂停报 Chief；attach×2/judge error 停批；
- 每格额外写 m0-4-schema trace 记录到 trace.jsonl（message + reward + run_meta/run_end），
  供 experiments/m2-5/nine_dim_m2.py C 臂消费（字段与 B4 rollout 对齐）。
"""
import datetime as _dt
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "experiments", "m3-5"))
sys.path.insert(0, os.path.join(REPO, "experiments", "m3-4"))
sys.path.insert(0, os.path.join(REPO, "experiments", "m3-3"))
sys.path.insert(0, os.path.join(REPO, "experiments", "m3-2"))
sys.path.insert(0, os.path.join(REPO, "src"))
sys.path.insert(0, os.path.join(REPO, "upstream", "tau2-bench", "src"))

RUN_ID = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-m3-6-c-nine-dim"
OUT_DIR = os.path.join(REPO, "experiments", "m3-6")
CELLS_DIR = os.path.join(OUT_DIR, "cells")
LOG = os.path.join(REPO, "experiments", "m3-6-logs")
TRACE_PATH = os.path.join(OUT_DIR, "trace.jsonl")
BATCH_CAP_USD = 10.2
TRIAL = 0
PAID = "--paid" in sys.argv  # 默认 dry-run，不跑付费格


def _log(msg: str) -> None:
    print(f"[{RUN_ID}] {msg}", flush=True)
    os.makedirs(LOG, exist_ok=True)
    with open(os.path.join(LOG, f"{RUN_ID}.log"), "a") as f:
        f.write(msg + "\n")


def _load_devreg46() -> list:
    p = os.path.join(REPO, "data", "splits", "retail50", "devreg46.json")
    with open(p) as f:
        spec = json.load(f)
    assert spec.get("status") == "FROZEN", "devreg46.json must be FROZEN"
    assert spec.get("test_intersection") == 0 and spec.get("holdout_intersection") == 0
    return [str(t) for t in spec["task_ids"]]


def main():
    tasks = _load_devreg46()
    _log(f"M3-6 C nine-dim rollout: tasks={len(tasks)} trial={TRIAL} "
         f"cap=${BATCH_CAP_USD} paid={PAID}")
    os.environ.setdefault("RETAIL_MCP_TASK", f"{tasks[0]}:{TRIAL}")
    from guard import preflight, BatchBudget
    pf = preflight(repo=REPO)
    _log(f"preflight ok={pf['ok']} checks={ {k: v[0] for k, v in pf['checks'].items()} }")
    if not pf["ok"]:
        _log("preflight FAILED → exit, no paid calls")
        return 2
    import subprocess
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO,
                          capture_output=True, text=True).stdout.strip()
    _log(f"exec HEAD={head}")

    if not PAID:
        # dry-run：只验证清单、frozen、预算与墙钟预估，不付费。
        est_per_cell = 0.19  # C 组 150 格实测 mean $0.1928
        est = len(tasks) * est_per_cell
        wall_est = len(tasks) * 150  # C 组实测 median 98.9s，保守 150s/格
        _log(f"DRY-RUN 46 格清单: {'/'.join(tasks)}")
        _log(f"cost estimate: 46 × ${est_per_cell} ≈ ${est:.2f} ≤ $10.2 ✓; "
             f"wall estimate ≈ {wall_est/60:.0f} min")
        return 0

    import run_group as rg
    rg.RUN_ID = RUN_ID
    rg.OUT_DIR = OUT_DIR
    rg.CELLS_DIR = CELLS_DIR
    rg.LOG = LOG
    rg.BATCH_CAP_USD = BATCH_CAP_USD
    rg.TRACE_OUT = TRACE_PATH
    os.makedirs(CELLS_DIR, exist_ok=True)
    batch = BatchBudget(max_cost_usd=BATCH_CAP_USD, next_cell_estimate_usd=rg.CELL_CAP_USD)
    import glob as _glob
    for p in sorted(_glob.glob(os.path.join(CELLS_DIR, "*.json"))):
        try:
            r = json.load(open(p))
            batch.spent += float(r.get("cost_usd", 0.0))
            batch.cells.append(r)
        except Exception:
            pass
    _log(f"resume preload: {len(batch.cells)} prior cells, spent=${batch.spent:.4f}")

    n_trips = 0
    completed = 0
    failed = None
    _attach_fail_streak = 0
    trace_f = open(TRACE_PATH, "a")
    for tid in tasks:
        prior = _glob.glob(os.path.join(CELLS_DIR, f"*-{tid}-{TRIAL}.json"))
        if prior:
            _log(f"cell {tid}:{TRIAL} already on disk, skip")
            continue
        if not batch.can_start_next():
            rec = batch.budget_exceeded_record()
            _log(f"batch cap reached before {tid}:{TRIAL}: {rec}")
            failed = "budget"
            break
        rec = rg.run_cell(tid, TRIAL, batch)
        batch.add_cell(rec)
        cell_path = os.path.join(CELLS_DIR, f"{RUN_ID}-{tid}-{TRIAL}.json")
        with open(cell_path, "w") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        completed += 1
        reward = (rec.get("result") or {}).get("reward")
        _log(f"cell {tid}:{TRIAL} done: reward={reward} ${rec['cost_usd']} "
             f"spent=${batch.spent:.4f} ({completed}/46)")
        if rec.get("guard_tripped") and reward is None:
            rec = json.load(open(cell_path))
            rec["result"] = {"reward": 0.0, "reward_basis": "guard_interrupt_scored_zero",
                             "note": f"guard {rec.get('guard_tripped')} per Chief ruling "
                                     "2026-11-29: scored 0, batch continues"}
            rec["termination_reason"] = "guard_" + str(rec.get("guard_tripped"))
            json.dump(rec, open(cell_path, "w"), ensure_ascii=False, indent=1)
            n_trips += 1
            _log(f"cell {tid}:{TRIAL} guard trip scored 0.0 per ruling; "
                 f"trips={n_trips}/5 (5 → pause & report)")
            if n_trips >= 5:
                failed = f"five_trips_pause:{tid}:{TRIAL}"
                break
        if rec.get("termination") == "infra_error" and not rec.get("guard_tripped"):
            failed = f"infra:{tid}:{TRIAL}"
            break
        if rec.get("termination") == "mcp_preflight_failed":
            _attach_fail_streak += 1
            if _attach_fail_streak >= 2:
                failed = f"attach_fail_streak2:{tid}:{TRIAL}"
                break
        else:
            _attach_fail_streak = 0
    trace_f.close()

    out = {
        "run_id": RUN_ID, "head": head, "paid": True,
        "n_tasks": len(tasks), "trial": TRIAL, "seed": 20261124,
        "completed": completed, "failed": failed, "n_guard_trips": n_trips,
        "spent_total_usd": round(batch.spent, 6), "batch_cap_usd": BATCH_CAP_USD,
    }
    with open(os.path.join(OUT_DIR, f"{RUN_ID}.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    _log(f"done → {OUT_DIR}/{RUN_ID}.json; spent=${batch.spent:.4f}; failed={failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
