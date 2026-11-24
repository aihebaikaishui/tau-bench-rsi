#!/usr/bin/env python3
"""统一入口：先注册自定义 Agent，再交给 τ²-bench CLI（M0-3b 验收项 ④⑥）。

为什么需要这层包装（不是可选的糖）：
- `src/tau2/cli.py:79-83`：`--agent` 的 `choices` 在 parser 构造时求值，
  注册晚一步就 `invalid choice`，所以必须在 `tau2.cli.main()` 之前注册；
- `src/tau2/utils/utils.py:17-25`：`TAU2_DATA_DIR` 未设时回落到 `<repo>/data`，
  而结果又写在 `DATA_DIR/simulations/`（`src/tau2/runner/batch.py:1226`），
  所以这里显式把它钉到上游 `data/`，run 结束后把新 run 回拷到 `experiments/`。

用法（参数与 `tau2 run` 完全一致，本脚本不额外解析业务参数）：

    uv run python scripts/run_tau2.py run --domain retail \
        --task-ids 3 46 67 76 99 --save-to m1-1-smoke --dry-run

不联网、不调模型的自检：

    uv run python scripts/run_tau2.py run --help
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab.artifacts import collect_new_runs, snapshot_runs  # noqa: E402
from retail_lab.judge import (  # noqa: E402
    apply_judge_override,
    require_judge_override,
)
from retail_lab.upstream import (  # noqa: E402
    UPSTREAM_DIR,
    UpstreamLockError,
    data_dir,
    ensure_locked,
)

SAVE_FLAGS = ("--save-to", "--output")


def _save_to_from_argv(argv: list[str]) -> str | None:
    for i, arg in enumerate(argv):
        for flag in SAVE_FLAGS:
            if arg == flag and i + 1 < len(argv):
                return argv[i + 1]
            if arg.startswith(flag + "="):
                return arg.split("=", 1)[1]
    return None


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    upstream = UPSTREAM_DIR
    try:
        commit = ensure_locked(upstream)  # commit 不符/工作树脏 → 直接失败，不跑实验
    except UpstreamLockError as exc:
        print(f"[run_tau2] 门禁拒绝：{exc}", file=sys.stderr)
        return 2
    os.environ["TAU2_DATA_DIR"] = str(data_dir(upstream))

    # judge 必须在 CLI 之前覆盖：上游 `evaluator_nl_assertions.py:118/121` 调用时查模块全局。
    judge = apply_judge_override()
    require_judge_override()
    print(
        f"[run_tau2] judge={judge['model']} source={judge['source']} "
        f"api_base={judge['args'].get('api_base')} "
        f"api_key_present={judge['api_key_present']}",
        file=sys.stderr,
    )

    from retail_lab.agents import register_all

    registered = register_all()
    if registered:
        print(f"[run_tau2] 注册自定义 Agent：{', '.join(registered)}", file=sys.stderr)
    print(f"[run_tau2] 上游 commit {commit}", file=sys.stderr)
    print(f"[run_tau2] TAU2_DATA_DIR={os.environ['TAU2_DATA_DIR']}", file=sys.stderr)

    from tau2.cli import main as tau2_main

    save_to = _save_to_from_argv(argv)
    before = snapshot_runs(data_dir(upstream))

    sys.argv = [str(REPO_ROOT / "scripts" / "run_tau2.py"), *argv]
    try:
        tau2_main()
    finally:
        # 即便上游 run 中途异常，也把已经写出的 run 捞回仓库，避免证据只留在 gitignore 目录里。
        copied = collect_new_runs(
            data_dir(upstream),
            before,
            REPO_ROOT / "experiments",
            run_name=save_to,
        )
        for path in copied:
            print(f"[run_tau2] 结果已落盘：{path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
