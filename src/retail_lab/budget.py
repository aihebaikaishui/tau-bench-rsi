"""P4 付费工程项：调用前预算检查（BudgetLedger）。

用户要求（2026-12-04）：预算门禁落实到**模型调用前**检查，避免事后结算
造成超支。语义：
- preflight 初始化预算账（从台账文件加载累计，或新账从 0 起）；
- 每次模型调用前 check_budget(est)：spent + est **≥** hard_cap →
  BudgetExceeded 拒发（不发起调用；用户原文「累计成本 ≥ 上限即拒发」）；
- 调用完成后 record(cost) 入账；
- 边界：恰达上限（==）即拒发、spent+est < cap 放行（两个方向都有测试）；
- **无真预留**：check 只读不锁额——单进程串行使用前提下无风险
  （复核 80 M80-M2 名实修正），并发使用前必须先加预留语义。
纯本地账本，零依赖；key/网关不在本模块（preflight 探测沿 M3 惯例）。
"""
from __future__ import annotations

import json
from pathlib import Path


class BudgetExceeded(Exception):
    """调用前预算检查不通过：拒发本次模型调用。"""


class BudgetLedger:
    def __init__(self, hard_cap_usd: float, ledger_path: Path | None = None,
                 preflight: bool = True):
        if hard_cap_usd <= 0:
            raise ValueError("hard_cap_usd 必须为正")
        self.hard_cap_usd = float(hard_cap_usd)
        self.ledger_path = Path(ledger_path) if ledger_path else None
        # preflight：初始化预算账——台账存在则加载累计（断点续跑防重计费）
        self.spent = 0.0
        self.n_calls = 0
        if self.ledger_path is not None and self.ledger_path.exists():
            with open(self.ledger_path, encoding="utf-8") as f:
                d = json.load(f)
            self.spent = float(d.get("spent", 0.0))
            self.n_calls = int(d.get("n_calls", 0))
        self._preflight_ok = bool(preflight)

    def check_budget(self, estimate_usd: float) -> None:
        """调用前检查（无预留，串行前提见类 docstring）：spent + est ≥
        hard_cap 即拒发（M80-M1 定死：与用户「≥ 上限即拒发」原文一致）。
        """
        if self.spent + float(estimate_usd) >= self.hard_cap_usd:
            raise BudgetExceeded(
                f"预算门禁拒发：已花 ${self.spent:.4f} + 预估 "
                f"${estimate_usd:.4f} ≥ 硬上限 ${self.hard_cap_usd:.2f}；"
                f"不发起本次模型调用（调用前检查，非事后结算）")

    def record(self, cost_usd: float, n_calls: int = 1) -> None:
        self.spent += float(cost_usd)
        self.n_calls += int(n_calls)
        if self.ledger_path is not None:
            tmp = self.ledger_path.with_name(
                self.ledger_path.name + f".tmp.{__import__('os').getpid()}")
            tmp.write_text(json.dumps(
                {"spent": self.spent, "n_calls": self.n_calls}), encoding="utf-8")
            __import__("os").replace(tmp, self.ledger_path)

    @property
    def remaining(self) -> float:
        return max(0.0, self.hard_cap_usd - self.spent)
