"""E4 统计脚本：重评翻转率 + pass^k（与 evaluate_outcome 共享证据与版本）。

- 重评翻转率（§2.2-5 M4 口径沿承）：固定配置对同轨迹重复评测，逐案
  记录重复间 verdict 变化——不覆盖原结果、翻转逐条留档；
- pass^k：包装 evl_core.outcome.pass_k 为数据集级任务聚合（任务级均值、
  异常/未完成分母透明——与单任务口径一致，不重复实现）。
"""
from __future__ import annotations

import json
from pathlib import Path


def reevaluation_flip_rate(repeats: list[list[dict]]) -> dict:
    """重评翻转率：repeats[i] = 第 i 次重复的逐案结果列表。

    每案键：{"key": <case 键>, "verdict": <核心判定>}（核心判定取
    统一主口径字段，由 runner 给定——本函数只做翻转统计不重新判定）。
    翻转=同一 case 在重复间 verdict 不一致；翻转案逐条留档含各次值。
    """
    by_case: dict[str, list] = {}
    for rep in repeats:
        for row in rep:
            by_case.setdefault(str(row["key"]), []).append(row.get("verdict"))
    flips, stable = [], []
    for key, verdicts in by_case.items():
        if len(set(map(str, verdicts))) > 1:
            flips.append({"key": key, "verdicts": verdicts})
        else:
            stable.append(key)
    n = len(by_case)
    return {
        "n_cases": n, "n_flipped": len(flips),
        "flip_rate": (len(flips) / n) if n else None,
        "flipped_cases": flips,      # 翻转明细留档（不覆盖原结果）
        "stable_cases": stable,
        "n_repeats": len(repeats),
        "note": "翻转逐条留档；原始各次结果不覆盖",
    }


def task_level_pass_k(task_runs: dict[str, list[dict]], k: int) -> dict:
    """数据集级 pass^k：task_runs={task_id: [k 次 run]}→任务级均值。

    沿 evl_core.outcome.pass_k 的单任务口径（全成记 1、异常进分母），
    本函数只做任务级聚合，不重复实现判定。
    """
    from retail_lab.evl_core.outcome import pass_k

    per_task = {}
    for task_id, runs in task_runs.items():
        per_task[task_id] = pass_k(runs, k=k)
    values = [v["pass_k"] for v in per_task.values()
              if v["pass_k"] is not None]
    return {
        "k": k,
        "n_tasks": len(per_task),
        "n_aborted_tasks": sum(1 for v in per_task.values()
                               if v["status"] == "aborted"),
        "mean_pass_k": (sum(values) / len(values)) if values else None,
        "per_task": per_task,
        "note": "pass^k 任务级均值；异常任务分母透明；与 pass@k 严格区分",
    }
