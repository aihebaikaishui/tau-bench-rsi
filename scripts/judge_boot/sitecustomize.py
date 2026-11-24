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
retail_lab 导入失败会**直接退出进程（`os._exit(78)`）**，不允许静默落回上游默认
judge —— 因为 `site.execsitecustomize()` 会吞掉异常、只打一行日志，`raise` 拦不住。

配置 JSON 形状（由 `scripts/run_tau2.py` 写入）：

    {"model": "anthropic/zai.glm-5", "args": {"reasoning_effort": "low"},
     "base_url": "http://127.0.0.1:8787", "api_key_source": "env:KARE_GATEWAY_KEY"}
"""

from __future__ import annotations

import json
import os
import sys


def _fail(reason: str) -> "NoReturn":
    """配置坏了必须让**子进程**死掉，而不是靠 raise。

    CPython 的 `site.execsitecustomize()` 会捕获 sitecustomize 抛出的异常，只
    打一行 "Error in sitecustomize" 然后继续启动（实测 rc=0、业务代码照跑）。
    那样 worker 会在覆盖未生效的情况下静默用上游 gpt-5.4-mini —— 正是要堵的
    失效模式。所以先写 stderr，再 `os._exit(78)`（EX_CONFIG，sysexits.h）。
    """
    sys.stderr.write("[judge_boot] 致命配置错误：%s\n" % reason)
    sys.stderr.flush()
    os._exit(78)


def _boot() -> None:
    raw = os.environ.get("KARE_JUDGE_CONFIG")
    if not raw:
        return
    try:
        cfg = json.loads(raw)
    except json.JSONDecodeError as exc:
        _fail(f"KARE_JUDGE_CONFIG 不是合法 JSON: {exc}")
    if not isinstance(cfg, dict):
        _fail("KARE_JUDGE_CONFIG 必须是 JSON object")

    try:
        from retail_lab.judge import apply_judge_override
    except ImportError as exc:
        _fail(f"retail_lab 不可导入，PYTHONPATH 必须包含仓库 src: {exc}")

    try:
        record = apply_judge_override(
            model=cfg.get("model"),
            args=cfg.get("args"),
            base_url=cfg.get("base_url"),
            revision=cfg.get("revision"),
        )
    except Exception as exc:  # noqa: BLE001 - 覆盖失败同样不能继续跑
        _fail(f"apply_judge_override 失败: {type(exc).__name__}: {exc}")

    sys.stderr.write(
        "[judge_boot] pid=%d judge=%s args=%s\n"
        % (os.getpid(), record["model"], json.dumps(record["args"], ensure_ascii=False))
    )


_boot()
