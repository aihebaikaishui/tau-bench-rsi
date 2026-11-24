"""实验产物落盘约定（M0-3b 验收项 ⑥）。

上游把结果写进 `DATA_DIR/simulations/<run_name>/results.json`
（`src/tau2/runner/batch.py:1219-1227`），而 `DATA_DIR` 就是上游数据根——
不能为了落盘把 `TAU2_DATA_DIR` 指到 `experiments/`，那样连 tasks/DB 都读不到。
所以入口在 run 结束后把新生成的 run 目录**回拷**到 `experiments/<run_name>/`，
仓库内始终有一份证据，上游目录仍可随时丢弃重建。
"""

from __future__ import annotations

import shutil
from pathlib import Path

SKIP_SUFFIXES = (".lock",)


def simulations_root(data_root: Path) -> Path:
    """上游 `data/simulations/` 目录。"""
    return Path(data_root) / "simulations"


def snapshot_runs(data_root: Path) -> set[str]:
    """当前已存在的 run 名集合，用于 run 前后做差。"""
    root = simulations_root(data_root)
    if not root.is_dir():
        return set()
    return {p.name for p in root.iterdir() if p.is_dir()}


def collect_new_runs(
    data_root: Path,
    before: set[str],
    dest_root: Path,
    *,
    run_name: str | None = None,
) -> list[Path]:
    """把 `before` 之后新增的 run 目录拷进 `dest_root`，返回落盘路径。

    `run_name` 给了就只收这一个（对应 `--save-to`），否则收全部新增。
    """
    root = simulations_root(data_root)
    if not root.is_dir():
        return []
    names = [run_name] if run_name else sorted(snapshot_runs(data_root) - before)
    copied: list[Path] = []
    for name in names:
        src = root / name
        if not src.is_dir():
            continue
        dest = Path(dest_root) / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            src,
            dest,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns(*SKIP_SUFFIXES),
        )
        copied.append(dest)
    return copied
