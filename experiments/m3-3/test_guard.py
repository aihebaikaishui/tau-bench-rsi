#!/usr/bin/env python
"""桩自测：证明三重闸三阈值（调用数/墙钟/成本）都真触发并落 infra_error。

不调真实模型、不花一分钱（CELL/BATCH 阈值注入为极小值，桩事件喂 CellGuard）。
跑法：.venv/bin/python experiments/m3-3/test_guard.py
"""

from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))

from guard import (  # noqa: E402
    BatchBudget, CellGuard, usage_event_cost,
    CELL_MAX_LLM_CALLS, CELL_MAX_WALL_S, CELL_MAX_COST_USD, BATCH_MAX_COST_USD,
)


def _usage_ev(inp=0, out=0, cr=0, cw=0):
    return {"type": "status", "usage": {
        "inputTokens": inp, "outputTokens": out,
        "cacheReadTokens": cr, "cacheWriteTokens": cw}}


def test_llm_calls_threshold():
    g = CellGuard("0", 0, max_llm_calls=40, max_wall_s=600, max_cost_usd=0.35)
    for _ in range(41):
        g.feed_event(_usage_ev())
    assert g.tripped and g.tripped_reason == "llm_calls_exceeded", g.tripped_reason
    rec = g.infra_error_record("test-run")
    assert rec["error"] == "infra_error"
    assert rec["guard_tripped"] == "llm_calls_exceeded"
    assert rec["llm_calls"] == 41
    assert "llm_calls_exceeded" in rec["termination_reason"]
    assert rec["evaluated"] is False
    print("PASS llm_calls: 41 > 40 → infra_error:",
          rec["termination_reason"][:80])


def test_wall_clock_threshold():
    g = CellGuard("0", 0, max_llm_calls=40, max_wall_s=0.2, max_cost_usd=0.35)
    time.sleep(0.3)
    g.feed_event(_usage_ev())  # 任一事件触发 check()
    assert g.tripped and g.tripped_reason == "wall_clock_exceeded", g.tripped_reason
    rec = g.infra_error_record("test-run")
    assert rec["guard_tripped"] == "wall_clock_exceeded"
    assert rec["wall_s"] >= 0.3
    print("PASS wall_clock: 0.3s > 0.2s → infra_error:",
          rec["termination_reason"][:80])


def test_cost_threshold():
    # 一条事件 $0.36 > $0.35
    g = CellGuard("0", 0, max_llm_calls=40, max_wall_s=600, max_cost_usd=0.35)
    g.feed_event(_usage_ev(inp=100_000, out=2_000, cr=10_000_000, cw=0))
    # 100k*3/1M + 2k*15/1M + 10M*0.3/1M = 0.30 + 0.03 + 3.0 = $3.33 → 用小一点的：
    assert g.tripped and g.tripped_reason == "cell_cost_exceeded", g.tripped_reason
    rec = g.infra_error_record("test-run")
    assert rec["guard_tripped"] == "cell_cost_exceeded"
    assert rec["cost_usd"] > 0.35
    print("PASS cell_cost: $%.4f > $0.35 → infra_error:" % rec["cost_usd"],
          rec["termination_reason"][:60])


def test_no_trip_under_limits():
    g = CellGuard("0", 0, max_llm_calls=40, max_wall_s=600, max_cost_usd=0.35)
    for _ in range(40):
        g.feed_event(_usage_ev(inp=1000, out=200))
    assert not g.tripped
    print("PASS under_limits: 40 calls、$%.6f 不触发" % g.cost_usd)


def test_batch_budget():
    b = BatchBudget(max_cost_usd=1.5, next_cell_estimate_usd=0.35)
    assert b.can_start_next()
    # 4 格各 $0.30 → $1.20，+0.35 预估 > 1.5 → 停
    for i in range(4):
        b.add_cell({"task_id": str(i), "trial": 0, "cost_usd": 0.30})
    assert not b.can_start_next()
    rec = b.budget_exceeded_record()
    assert rec["error"] == "budget_exceeded" and rec["spent_usd"] == 1.2
    # guard_tripped 记账
    b2 = BatchBudget()
    b2.add_cell({"task_id": "0", "trial": 0, "cost_usd": 0.1, "guard_tripped": "llm_calls_exceeded"})
    assert b2.guard_tripped == ["0:0:llm_calls_exceeded"]
    print("PASS batch: 4×$0.30=$1.20 +0.35 > $1.5 → budget_exceeded 停")


def test_usage_event_cost_pricing():
    # K3 定价口径：input $3/1M、output $15/1M、cache_read $0.30/1M、cache_write $3.75/1M
    c = usage_event_cost({"inputTokens": 1_000_000, "outputTokens": 0,
                          "cacheReadTokens": 0, "cacheWriteTokens": 0})
    assert abs(c - 3.0) < 1e-9
    c = usage_event_cost({"inputTokens": 0, "outputTokens": 1_000_000,
                          "cacheReadTokens": 0, "cacheWriteTokens": 0})
    assert abs(c - 15.0) < 1e-9
    c = usage_event_cost({"inputTokens": 0, "outputTokens": 0,
                          "cacheReadTokens": 1_000_000, "cacheWriteTokens": 0})
    assert abs(c - 0.30) < 1e-9
    c = usage_event_cost({"inputTokens": 0, "outputTokens": 0,
                          "cacheReadTokens": 0, "cacheWriteTokens": 1_000_000})
    assert abs(c - 3.75) < 1e-9
    print("PASS pricing: 四档单价与 configs/pricing.yaml v2026-11-26.4 一致")


def test_constants_match_directive():
    assert CELL_MAX_LLM_CALLS == 40
    assert CELL_MAX_WALL_S == 600
    assert CELL_MAX_COST_USD == 0.35
    assert BATCH_MAX_COST_USD == 1.5
    print("PASS constants: cell 40 calls / 600s / $0.35；batch $1.5（Chief m02800）")


if __name__ == "__main__":
    test_constants_match_directive()
    test_llm_calls_threshold()
    test_wall_clock_threshold()
    test_cost_threshold()
    test_no_trip_under_limits()
    test_batch_budget()
    test_usage_event_cost_pricing()
    print("\nALL GUARD TESTS PASSED（零付费，无真实模型调用）")
