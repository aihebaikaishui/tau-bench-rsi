#!/usr/bin/env python
"""M2-6 配对 Bootstrap 复算脚本（只读产物，不写任何实验数据）。

用法：
    .venv/bin/python reports/m2-6-bootstrap.py            # 全部表格
    .venv/bin/python reports/m2-6-bootstrap.py --table t4 # 只算 Test50 B4 vs A

口径：
- 配对单位：Test50 为 (task_id, trial) 共 150 格；Dev/Reg 为 task_id 共 46 条。
- 重采样：10,000 次，有放回，按配对差值均值。
- 随机源：random.Random(20261124) —— **本脚本内部**用一个实例单流消费（不是全报告唯一来源：
  §4.5 的 LOO 由 experiments/m2-6/analyze_loo.py 产出，它有自己的单流顺序），按以下固定顺序消费，
  顺序变了数字就会变，所以必须照抄：
    1) Test50 B1..B4 vs A（格级）
    2) Test50 B1..B4 vs A（任务级，逐任务对 3 trial 取均值）
    3) Dev/Reg B1..B4 vs A（任务级）
    4) Test50 相邻链 A→B1→B2→B3→B4
- 区间：percentile 法取 2.5% / 97.5%，不插值（直接取排序后第 250/9750 个样本）。
- 本脚本不产出 §4.5：把 LOO 的 skills 用本脚本的单流顺序算，CI 是 [−0.1667,+0.1667] 一类的合法变体；
  §4.5 用 analyze_loo.py 的单流顺序得 [−0.2000,+0.2000]（skills）。两种都合法，差在随机流顺序，不是手改。
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261124
N_BOOT = 10000
LO, HI = 250, 9750  # percentile 2.5 / 97.5 when N_BOOT = 10000

TEST50 = {
    "A": ["experiments/m1-k3-A-002/trace.jsonl"],
    "B1": ["experiments/m2-4-b1-merged/trace.jsonl"],
    "B2": ["experiments/m2-4-b2-merged/trace.jsonl"],
    "B3": ["experiments/m2-4-b3/trace.jsonl"],
    "B4": ["experiments/m2-4-b4/trace.jsonl"],
}
DEVREG = {
    "A": [
        "experiments/m1-8-cal-pilot/trace.jsonl",
        "experiments/m1-8-rollout-dev2/trace.jsonl",
        "experiments/m1-8-rollout-reg/trace.jsonl",
    ],
    "B1": ["experiments/m2-5-b1-rollout/trace.jsonl"],
    "B2": ["experiments/m2-5-b2-rollout/trace.jsonl"],
    "B3": ["experiments/m2-5-b3-rollout/trace.jsonl"],
    "B4": ["experiments/m2-5-b4-rollout/trace.jsonl"],
}


def load(paths, cell_level):
    out = {}
    for rel in paths:
        for line in open(ROOT / rel, encoding="utf-8"):
            rec = json.loads(line)
            if rec.get("record_kind") != "reward":
                continue
            key = (rec["task_id"], rec["trial"]) if cell_level else rec["task_id"]
            out[key] = rec["reward"]
    return out


def task_level(rewards):
    bucket = {}
    for (task, _trial), value in rewards.items():
        bucket.setdefault(task, []).append(value)
    return {task: statistics.mean(vals) for task, vals in bucket.items()}


def paired(rng, arm, base):
    keys = sorted(base)
    diffs = [arm[k] - base[k] for k in keys]
    obs = statistics.mean(diffs)
    samples = sorted(statistics.mean(rng.choice(diffs) for _ in diffs) for _ in range(N_BOOT))
    return {
        "n_pairs": len(keys),
        "mean_arm": round(statistics.mean(arm[k] for k in keys), 4),
        "mean_base": round(statistics.mean(base[k] for k in keys), 4),
        "delta": round(obs, 4),
        "ci95": [round(samples[LO], 4), round(samples[HI], 4)],
        "better": sum(1 for d in diffs if d > 0),
        "worse": sum(1 for d in diffs if d < 0),
        "same": sum(1 for d in diffs if d == 0),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--table", choices=["t1", "t2", "t3", "t4"], default=None)
    args = parser.parse_args()

    rng = random.Random(SEED)  # 唯一随机源，消费顺序见模块 docstring
    t50 = {k: load(v, cell_level=True) for k, v in TEST50.items()}
    dr = {k: load(v, cell_level=False) for k, v in DEVREG.items()}
    out = {}

    if args.table in (None, "t1"):  # 报告 §1
        out["test50_cell"] = {a: paired(rng, t50[a], t50["A"]) for a in ("B1", "B2", "B3", "B4")}
    if args.table in (None, "t2"):  # 报告 §1 任务级
        at = task_level(t50["A"])
        out["test50_task"] = {
            a: paired(rng, task_level(t50[a]), at) for a in ("B1", "B2", "B3", "B4")
        }
    if args.table in (None, "t3"):  # 报告 §2
        out["devreg46"] = {a: paired(rng, dr[a], dr["A"]) for a in ("B1", "B2", "B3", "B4")}
    if args.table in (None, "t4"):  # 报告 §3
        chain = ["A", "B1", "B2", "B3", "B4"]
        out["chain"] = {
            f"{x}->{y}": paired(rng, t50[y], t50[x]) for x, y in zip(chain, chain[1:])
        }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
