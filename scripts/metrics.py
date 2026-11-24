#!/usr/bin/env python3
"""M0-5b 入口：从一条 run 的 `trace.jsonl` 机械复算指标。

用法：
    uv run --no-sync python scripts/metrics.py experiments/m0-calib/rest/trace.jsonl
    uv run --no-sync python scripts/metrics.py <trace.jsonl> --json
    uv run --no-sync python scripts/metrics.py <trace.jsonl> --k 1 3 5

口径见 `docs/EXPERIMENTS.md`（M0-5a）与 `docs/DESIGN.md §5.12`；官方判定逻辑直接调用
`tau2.metrics.agent_metrics.is_successful` / `pass_hat_k`，不复制不改写。
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from retail_lab.metrics import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
