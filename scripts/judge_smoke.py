#!/usr/bin/env python3
"""判分模型真实调用冒烟：证明 judge 实际走 Bedrock GLM-5 网关（M0-3b ⑧ 真实证据）。

只发 **1 次** judge 调用（Retail 真实任务的 nl_assertions），回答三件事：
1. 运行时覆盖是否真的改变了 judge 路由（响应体 `model` / `response_model`）；
2. GLM-5 的输出能否被上游 `evaluator_nl_assertions.py` 消费（`judge_calls()` 的
   `fence_stripped` + 返回 `checks` 条数）；
3. 这次调用花了多少 token / 上游自报 cost（供 M0-4 自算 cost 对账）。

成本纪律：demo 付费上限 ¥20（QA Q5），本脚本 1 次调用远低于该额度。

用法（key 只从环境读，不落盘）：

    export KARE_GATEWAY_KEY=...          # 网关自己的门禁 key
    uv run --no-sync python scripts/judge_smoke.py

输出：一行 `[judge-smoke] {...}` JSON 证据，可直接贴进文档。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab.judge import (  # noqa: E402
    apply_judge_override,
    judge_calls,
    require_judge_override,
    uninstall_generate_hook,
)
from retail_lab.upstream import UPSTREAM_DIR, data_dir, ensure_locked  # noqa: E402


def pick_task() -> tuple[str, list[str]]:
    """取第一条带 nl_assertions 的 Retail 任务（无模型调用，纯文件读取）。"""
    tasks = json.loads(
        (data_dir(UPSTREAM_DIR) / "tau2/domains/retail/tasks.json").read_text()
    )
    for task in tasks:
        criteria = task.get("evaluation_criteria") or {}
        assertions = criteria.get("nl_assertions") or []
        if assertions:
            return str(task["id"]), list(assertions)
    raise SystemExit("retail tasks.json 里没有带 nl_assertions 的任务")


def main() -> int:
    ensure_locked(UPSTREAM_DIR)
    record = apply_judge_override()
    require_judge_override()

    task_id, assertions = pick_task()

    from tau2.data_model.message import AssistantMessage, UserMessage
    from tau2.evaluator import evaluator_nl_assertions as evaluator

    try:
        checks = evaluator.NLAssertionsEvaluator.evaluate_nl_assertions(
            [
                UserMessage.text("Hi, I want to return the tablet I bought last week."),
                AssistantMessage.text(
                    "I can help with that. Could you share the order id?"
                ),
            ],
            assertions,
        )
        calls = judge_calls()
    finally:
        uninstall_generate_hook()

    evidence = {
        "task_id": task_id,
        "assertions_in_task": len(assertions),
        "checks_returned": len(checks),
        "judge_record": {
            "model": record["model"],
            "args": record["args"],
            "source": record["source"],
            "is_upstream_default": record["is_upstream_default"],
            "upstream_original": record["upstream_original"],
            "api_key_source": record["api_key_source"],
            "api_key_present": record["api_key_present"],
        },
        "calls": calls,
        "checks": [c.model_dump() for c in checks],
    }
    print("[judge-smoke] " + json.dumps(evidence, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
