"""P4 门禁①路线 B：增强能力挂回原生 Orchestrator（不改上游文件）。

`P4Orchestrator(Orchestrator)` 只包外壳：
- budget：**每次生成步之前**调用前预算检查（from/to==AGENT 时，下一动作
  是模型调用即检查；拒发时抛 BudgetExceeded 由驱动停批）；
- checkpoint：step 边界保存（对齐 P2 已声明的「step 边界 vs agent 生成
  边界差一拍」——本类以 step 为准，差拍语义写入 ck cursor）；
- 耗时分账：run 结束输出 wall/LLM/harness 三账（LLM=各消息
  generation_time_seconds 之和；harness=wall−LLM），供 10% 门槛按
  Harness 开销口径评估（用户 2026-12-04 要求）。
run_sim 降级为离线根因验证工具；正式链路 = 本类 + run_trace。
"""
from __future__ import annotations

import time
from typing import Any, Optional

from tau2.orchestrator.orchestrator import Orchestrator, Role

from retail_lab.budget import BudgetLedger
from retail_lab.sim_runtime import CheckpointStore


class P4Orchestrator(Orchestrator):
    def __init__(self, *args, ck_store: Optional[CheckpointStore] = None,
                 budget: Optional[BudgetLedger] = None,
                 call_estimate_usd: float = 0.0,
                 config_sha: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self.ck_store = ck_store
        self.budget = budget
        self.call_estimate_usd = float(call_estimate_usd)
        self.config_sha = str(config_sha)

    def step(self) -> None:
        # 调用前预算检查：下一动作若是 agent 生成（模型调用），先查账
        if self.budget is not None and self.to_role == Role.AGENT:
            self.budget.check_and_reserve(self.call_estimate_usd)
        super().step()
        # checkpoint 挂在 step 边界（P2 声明的差拍在此对齐为准）
        if self.ck_store is not None and self.step_count >= 1:
            self.ck_store.save(
                step=self.step_count, agent_state=self.agent_state,
                user_state=self.user_state, env=self.environment,
                cursor=f"orch-step-{self.step_count}",
                incoming=self.message,
                config_sha=self.config_sha or None)

    def run_p4(self) -> dict:
        """run() + 耗时分账 + complete 标记。"""
        t0 = time.perf_counter()
        sim = self.run()
        wall_s = time.perf_counter() - t0
        llm_s = sum(
            float(getattr(m, "generation_time_seconds", None) or 0.0)
            for m in self.get_trajectory())
        accounting = {
            "wall_s": round(wall_s, 4),
            "llm_s": round(llm_s, 4),
            "harness_s": round(max(0.0, wall_s - llm_s), 4),
            "harness_ratio": (round((wall_s - llm_s) / wall_s, 4)
                              if wall_s > 0 else None),
            "note": "LLM=消息 generation_time_seconds 之和；harness=wall−LLM",
        }
        if self.ck_store is not None:
            self.ck_store.complete()
        return {"simulation": sim, "accounting": accounting}
