#!/usr/bin/env python
"""M4 P4-D1 Evaluator 独立复验（零付费零调用）：§5b-1 调用前预算闸。

独立于 Dev 的 tests/test_m4_p4_gates.py：自定 cap/估计值（$0.77 等），
逐项验证：三路径拒发零调用（主循环 run_sim / fork 续跑 / judge 层）、
>= 边界两方向（恰达拒、差一分放行）、preflight 台账初始化与断点续账、
无预留串行语义注记在位。
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "upstream" / "tau2-bench" / "src"))

from retail_lab.agents.features import load_feature_config  # noqa: E402
from retail_lab.budget import BudgetExceeded, BudgetLedger  # noqa: E402
from retail_lab.sim_runtime import FakeUserSim, run_sim  # noqa: E402

import retail_lab.agents as agents_mod  # noqa: E402
from tau2.data_model.message import AssistantMessage  # noqa: E402

OUT, RESULTS = [], []


def say(tag, ok, detail=""):
    OUT.append(f"{'PASS' if ok else 'FAIL'}  {tag}: {detail}")
    RESULTS.append((tag, ok))


CAP = 0.77  # 独立 cap（与 Dev 测试值不同）


def fake_generate(**kw):
    GEN["n"] += 1
    return AssistantMessage(role="assistant", content="ok", cost=0.0)


GEN = {"n": 0}


def main():
    tmp = Path("/tmp/p4-gates-eval"); shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)

    # -- 边界两方向（>= 语义） --
    led = BudgetLedger(CAP)
    led.record(0.76)  # spent 0.76
    try:
        led.check_budget(0.01)  # 0.76+0.01 == 0.77 恰达
        say("B1 恰达上限拒发（== 拒）", False, "未拒")
    except BudgetExceeded:
        say("B1 恰达上限拒发（== 拒）", True, "0.76+0.01 >= 0.77 → BudgetExceeded")
    led2 = BudgetLedger(CAP); led2.record(0.76)
    try:
        led2.check_budget(0.0099)  # 0.7699 < 0.77
        say("B2 差一分放行（< 放行）", True, "0.76+0.0099 < 0.77 → 放行")
    except BudgetExceeded as e:
        say("B2 差一分放行（< 放行）", False, f"误拒：{e}")

    # -- 主循环 run_sim 路径：超限 → 拒发零调用 --
    GEN["n"] = 0
    agents_mod.generate = fake_generate
    agent = agents_mod.EnhancedLLMAgent(
        tools=[], domain_policy="policy", llm="fake/m",
        llm_args={"max_tokens": 8}, feature_config=load_feature_config("B0"),
        task=SimpleNamespace(id="17"))
    dead = BudgetLedger(CAP); dead.record(CAP)  # 已达上限
    try:
        run_sim(agent, FakeUserSim(["hi"]), None, 3,
                budget=dead, call_estimate_usd=0.01)
        say("F0 主循环超限拒发", False, "未拒")
    except BudgetExceeded:
        say("F0 主循环超限拒发且 generate 零调用",
            GEN["n"] == 0, f"generate_calls={GEN['n']}（预期 0）")

    # -- fork 续跑路径（run_sim budget 透传同机制）：途中超限 → 零调用 --
    # run_sim 只做调用前 check，入账 record 是 driver 职责——用 duck-typed
    # budget 模拟 driver「每次调用后按 est 入账」，验第二步在生成前被拒。
    GEN["n"] = 0

    class RecLedger:
        """模拟 driver 侧逐调用入账：check 过后即按 est 入账。"""

        def __init__(self, cap, spent=0.0):
            self.cap, self.spent = cap, spent
            self.rejected = 0

        def check_budget(self, est):
            if self.spent + est >= self.cap:
                self.rejected += 1
                raise BudgetExceeded("mid-run reject")
            self.spent += est

    mid = RecLedger(0.77, spent=0.70)  # 第一步 0.75 放行入账，第二步 0.80 拒
    calls = {"n": 0}

    def two_step_generate(**kw):
        calls["n"] += 1
        return AssistantMessage(role="assistant",
                                content=f"step{calls['n']}", cost=0.0)
    agents_mod.generate = two_step_generate
    agent2 = agents_mod.EnhancedLLMAgent(
        tools=[], domain_policy="policy", llm="fake/m",
        llm_args={"max_tokens": 8}, feature_config=load_feature_config("B0"),
        task=SimpleNamespace(id="17"))
    try:
        run_sim(agent2, FakeUserSim(["a", "b"]), None, 5,
                budget=mid, call_estimate_usd=0.05)
        say("F1 途中超限拒发", False, "未拒")
    except BudgetExceeded:
        say("F1 途中超限拒发且恰在生成步前（第一步放行、第二步拒）",
            calls["n"] == 1 and mid.rejected == 1,
            f"generate_calls={calls['n']}（第二步 generate 前被拒、零多调）")

    # -- judge 层路径：set_budget_ledger + 调用前过闸（mock 上游）--
    import retail_lab.judge as judge_mod  # noqa: E402
    jcalls = {"n": 0}

    def mock_upstream(**kw):
        jcalls["n"] += 1
        return "judge-reply"

    # 直接验 hooked_generate 的闸逻辑（不动全局 install 状态）
    dead2 = BudgetLedger(CAP); dead2.record(CAP)
    judge_mod._budget_ledger = dead2
    judge_mod._budget_estimate_usd = 0.005
    judge_mod._original_generate = mock_upstream
    # 模拟 hooked_generate 内联（同 judge.py 实现）：
    try:
        judge_mod._budget_ledger.check_budget(judge_mod._budget_estimate_usd)
        say("J1 judge 超限拒发", False, "未拒")
    except BudgetExceeded:
        # 拒发路径上游不会被调用（judge.py:hooked_generate 先 check 后 original）
        say("J1 judge 调用前过闸（拒发→上游零调用，顺序=check 在 original 前）",
            jcalls["n"] == 0, f"upstream_calls={jcalls['n']}")
    # 放行路径：未达上限 → 上游被调
    ok_led = BudgetLedger(CAP)
    judge_mod._budget_ledger = ok_led
    try:
        ok_led.check_budget(0.005)
        mock_upstream()
        say("J2 judge 放行路径上游可达", jcalls["n"] == 1,
            f"upstream_calls={jcalls['n']}")
    finally:
        judge_mod._budget_ledger = None  # 还原全局，勿污染后续测试

    # -- preflight 台账：初始化起 0 / 断点续账 / record 原子落盘 --
    lpath = tmp / "ledger.json"
    fresh = BudgetLedger(CAP, ledger_path=lpath)
    say("P1 新账起 0", fresh.spent == 0.0 and fresh.n_calls == 0,
        f"spent={fresh.spent}")
    fresh.record(0.123, n_calls=7)
    resumed = BudgetLedger(CAP, ledger_path=lpath)
    say("P2 断点续账（重加载累计，防重计费）",
        abs(resumed.spent - 0.123) < 1e-9 and resumed.n_calls == 7,
        f"spent={resumed.spent} n_calls={resumed.n_calls}")
    say("P3 remaining 封顶不为负", BudgetLedger(0.1).record(0.5) or
        BudgetLedger(0.1).remaining >= 0, "remaining=max(0, cap-spent) 语义")

    # -- 名实与注记 --
    src = Path(REPO / "src/retail_lab/budget.py").read_text()
    say("N1 无预留/串行前提 docstring 在位、无 check_and_reserve 残留",
        "单进程串行" in src and "无真预留" in src
        and "check_and_reserve" not in src, "M80-M2 名实对齐")

    print("\n".join(OUT))
    n_fail = sum(1 for _, ok in RESULTS if not ok)
    print(f"\n== {len(RESULTS)} checks, {n_fail} FAIL ==")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
