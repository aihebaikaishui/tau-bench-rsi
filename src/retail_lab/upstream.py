"""上游 τ²-bench 锁定版本的解析与断言（M0-3b）。

上游是 gitignore 的本地克隆（ADR-0004），uv.lock 对 path 依赖只锁版本不锁
commit，所以 commit 记在 `pyproject.toml` 的 `[tool.retail-lab.upstream]`，
由这里在每次入口启动前断言（ADR-0006）。
"""

from __future__ import annotations

import os
import subprocess
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
UPSTREAM_DIR = REPO_ROOT / "upstream" / "tau2-bench"


class UpstreamLockError(RuntimeError):
    """上游副本缺失或 commit 与锁定值不一致。"""


def pyproject() -> dict:
    with (REPO_ROOT / "pyproject.toml").open("rb") as fp:
        return tomllib.load(fp)


def locked_commit() -> str:
    """`pyproject.toml` 里记录的上游 40 位 commit。"""
    return pyproject()["tool"]["retail-lab"]["upstream"]["commit"]


def _git(*args: str, cwd: Path) -> str:
    # M76-1：剥宿主残缺 GIT_CONFIG_*（本机 git 环境注入缺陷会让子进程 git
    # 假失败）；纯环境清理，不改任何 git 语义。
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("GIT_CONFIG_")}
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
        env=env,
    ).stdout.strip()


def current_commit(upstream: Path = UPSTREAM_DIR) -> str:
    return _git("rev-parse", "HEAD", cwd=upstream)


def data_dir(upstream: Path = UPSTREAM_DIR) -> Path:
    """上游数据根。注意：它同时是输出根（`data/simulations/`）。

    `src/tau2/utils/utils.py:17-25`：`TAU2_DATA_DIR` 未设时回落到
    `<repo>/data`，所以入口必须显式设置，否则会在 cwd 下找 data/。
    """
    return (upstream / "data").resolve()


def ensure_locked(upstream: Path = UPSTREAM_DIR) -> str:
    """断言上游存在、commit 等于锁定值、工作树干净；返回 commit。"""
    if not upstream.is_dir():
        raise UpstreamLockError(
            f"找不到上游克隆：{upstream}\n"
            "按 README「运行方式」克隆：\n"
            "  git clone https://github.com/sierra-research/tau2-bench upstream/tau2-bench\n"
            f"  git -C upstream/tau2-bench checkout {locked_commit()}"
        )
    expected = locked_commit()
    actual = current_commit(upstream)
    if actual != expected:
        raise UpstreamLockError(
            f"上游 commit 不符：期望 {expected}，实际 {actual}（{upstream}）\n"
            "上游版本只能在 docs/M0-UPSTREAM.md 重新核实后升级；"
            "先 `git -C upstream/tau2-bench checkout " + expected + "`。"
        )
    dirty = _git("status", "--porcelain", cwd=upstream)
    if dirty:
        raise UpstreamLockError(
            "上游工作树不干净，实验证据不可信（不得修改上游文件；judge 换模型走"
            "运行时覆盖 src/retail_lab/judge.py，见 ADR-0008）：\n" + dirty
        )
    return actual
