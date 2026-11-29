#!/usr/bin/env python
"""M3-7 主比较：C vs B4 配对 Bootstrap（任务级，Review M65-4 收口）。

口径：
- 单位 = 任务级 3-trial 平均 reward（50 个 Test 任务，paired: 同 (task, trial) 同 seed）。
- diff = mean(C_task_means) - mean(B4_task_means)。
- Bootstrap 10,000 次重采样任务（50 个任务有放回），percentile 法 95% CI（2.5/97.5）。
- seed=20261124（与 frozen seed 一致），numpy RandomState 顺序=先抽任务索引再算差，
  单线程，结果可复现。
- MDE（n=50 任务、α=0.05 双侧、paired）：d = (t_{0.975,49} * sd_task_diff) / sqrt(50)，
  即在 80% power 下能以 95% 置信检测到的最小真实差异近似半宽。

输入：experiments/m3-5/paired_vs_b4.json（task_ids, c[task][trial], b4[task][trial]）。
运行：.venv/bin/python experiments/m3-5/paired_bootstrap.py
"""
import json
import numpy as np

SEED = 20261124
N_BOOT = 10_000

data = json.load(open(__file__.replace("paired_bootstrap.py", "paired_vs_b4.json")))
ids = data["task_ids"]
c = np.array([np.mean(trials) for trials in data["c"]])              # task means (n=50)
b4 = np.array([np.mean(trials) for trials in data["b4"]])

assert len(ids) == len(c) == len(b4) == 50

diff = c - b4                       # paired per-task diffs
point = float(diff.mean())

rng = np.random.RandomState(SEED)
n = len(diff)
boot = np.empty(N_BOOT)
for i in range(N_BOOT):
    idx = rng.randint(0, n, size=n)  # resample TASKS with replacement
    boot[i] = diff[idx].mean()

lo, hi = np.percentile(boot, [2.5, 97.5])

# MDE: half-width with t-dist approximation
from math import sqrt
t_crit = 2.0096  # t_{0.975, 49}
mde_half = t_crit * diff.std(ddof=1) / sqrt(n)

print(f"point diff (C-B4, task-level 3-trial means, n=50): {point:+.4f}")
print(f"bootstrap 95% CI (percentile, 10k, seed {SEED}): [{lo:+.4f}, {hi:+.4f}]")
print(f"significant at 5%: {not (lo <= 0 <= hi)}")
print(f"MDE half-width (t, alpha=0.05, n=50): {mde_half:+.4f}")
print(f"C mean {c.mean():.4f}  B4 mean {b4.mean():.4f}")
