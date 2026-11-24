"""子进程 judge 覆盖引导（M0-3b BLOCKER B1，见 docs/REVIEW.md）。

为什么需要它
------------
benchmark 模式强制 `workers>=1`（`src/tau2/runner/cli.py:284-296`），父进程经
`controller.py:375-389 _spawn_worker` 用 `subprocess.Popen([sys.executable, "-m",
"tau2.runner.worker", ...], env=os.environ.copy())` 起**独立解释器**；父进程里
`setattr` 覆盖的模块常量传不过去，worker 会静默用上游默认 judge
（gpt-5.4-mini），而 `frozen.json` 记的是 GLM-5 —— 记录与实际判定不一致。

做法
----
被 `PYTHONPATH` 前插后，Python 启动时自动 import 本文件（site 模块机制）。
只有设了 `KARE_JUDGE_CONFIG` 才生效，普通脚本/工具不受影响；配置解析或
retail_lab 导入失败会**直接抛错**，不允许静默落回上游默认 judge。

配置 JSON 形状（由 `scripts/run_tau2.py` 写入）：

    {"model": "anthropic/zai.glm-5", "args": {"reasoning_effort": "low"},
     "base_url": "http://127.0.0.1:8787", "api_key_source": "env:KARE_GATEWAY_KEY"}
"""

from __future__ import annotations

import json
import os
import sys


def _boot() -> None:
    raw = os.environ.get("KARE_JUDGE_CONFIG")
    if not raw:
        return
    try:
        cfg = json.loads(raw)
    except json.JSONDecodeError as exc:  # 配错就炸，别静默用默认 judge
        raise RuntimeError(f"KARE_JUDGE_CONFIG 不是合法 JSON: {exc}") from exc

    try:
        from retail_lab.judge import apply_judge_override
    except ImportError as exc:
        raise RuntimeError(
            "judge_boot 已激活但 retail_lab 不可导入；PYTHONPATH 必须包含仓库 src"
        ) from exc

    record = apply_judge_override(
        model=cfg.get("model"),
        args=cfg.get("args"),
        base_url=cfg.get("base_url"),
        revision=cfg.get("revision"),
    )
    sys.stderr.write(
        "[judge_boot] pid=%d judge=%s args=%s\n"
        % (os.getpid(), record["model"], json.dumps(record["args"], ensure_ascii=False))
    )


_boot()
