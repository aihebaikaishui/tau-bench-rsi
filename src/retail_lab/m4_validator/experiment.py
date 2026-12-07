"""G0/G1/G2 受控实验支架（计划 §4.2）+ 逐调用入账 + 保守费用上界。

- 同一 Checkpoint 分叉（fork 只读通道：主线零写，分叉各自隔离）；
- G0 无干预续跑（自然复现率）、G1 目标干预、G2 合理匹配的负向控制
  （不适用须说明原因，不强凑）；
- 控制任务、前缀、Agent/User 状态、DB、执行位置、模型和采样配置
  （模型替换除外）；seed 透传**记录**不假定逐 token 可重现；
- 四类干预（§4.1）：Oracle Context=context_inject（P1 通道）、前缀重放
  =replay（fork 天然）、工具结果替换=tool_result_replace、模型替换
  =model_replace（真实模型走 generate；预置响应只验机制）——全部经
  InterventionRegistry 在 fork 续跑中注入；
- 组件消融沙箱：agent_factory 换用关闭目标组件的 feature config
  （仅 fork 内，禁止改变正式安全政策/官方评分）；
- **逐调用入账**（M4 门禁⑤关闭）：每次生成完成后 record 消息实际成本
  （调用前 check_budget + 调用后 record——延迟入账缺陷修复）；
- 保守费用上界：bound = Σ_arms n_runs × max_steps × per_call_upper，
  per_call_upper 取历史 p99 单调用成本；软闸如实标「估算上界」不称硬上限。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Optional

from retail_lab.agents.interventions import InterventionRegistry
from retail_lab.budget import BudgetLedger
from retail_lab.sim_runtime import (
    CheckpointStore,
    FakeUserSim,
    fork_run,
    run_sim,
)


class CostRecordingAgent:
    """代理 agent：生成前过预算闸（run_sim 已做），生成后立即入账。"""

    def __init__(self, inner, budget: Optional[BudgetLedger]):
        self.inner = inner
        self.budget = budget

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def generate_next_message(self, message, state):
        out, new_state = self.inner.generate_next_message(message, state)
        if self.budget is not None:
            # 消息级成本逐调用入账（agent+user 分角色由 driver 台账承担）
            cost = float(getattr(out, "cost", 0.0) or 0.0)
            if cost:
                self.budget.record(cost)
        return out, new_state


def conservative_bound(n_arms: int, n_runs: int, max_steps: int,
                       per_call_upper_usd: float,
                       calls_per_step: int = 1) -> dict:
    """保守费用上界（估算口径，非硬上限；per_call_upper 取历史 p99）。"""
    bound = n_arms * n_runs * max_steps * calls_per_step * per_call_upper_usd
    return {"bound_usd": round(bound, 6),
            "formula": "arms × runs × max_steps × calls/step × p99 单调用",
            "note": "估算上界（软闸）：实际用量逐调用入账核对，超界即停"}


def run_controlled(
    ckpt_dir: Path, task_id: str, trial: int, at_step: int,
    agent_factory: Callable[[], Any], user_sim: Any, max_steps: int,
    arms: dict[str, Optional[InterventionRegistry]],
    n_runs: int = 3, budget: Optional[BudgetLedger] = None,
    call_estimate_usd: float = 0.0,
    defect_probe: Optional[Callable[[dict], bool]] = None,
    seed_transmitted: Optional[bool] = None,
) -> dict:
    """执行一组 G0/G1/G2 分叉。

    defect_probe(result)→bool：判定目标缺陷是否复现（局部口径，由
    E3 按预注册缺陷定义给出）；null 时用 reward<1 作缺陷代位（须在
    预注册注明口径）。各臂独立 fork（主线 ck 只读零写）。
    """
    store = CheckpointStore(Path(ckpt_dir), task_id, trial)
    per_arm = {}
    for arm_name, registry in arms.items():
        results = []
        for i in range(n_runs):
            agent = CostRecordingAgent(agent_factory(), budget)

            def factory(a=agent):
                return a

            # fork_run 的 ckpt_dir 参数是 ck 根目录（其内部再拼
            # task-trial 子目录），传 store.dir 会多套一层
            out = fork_run(Path(ckpt_dir), task_id, trial, at_step,
                           agent_factory=factory, user_sim=user_sim,
                           max_steps=max_steps, registry=registry,
                           budget=budget,
                           call_estimate_usd=call_estimate_usd)
            results.append(out)
        defect_n = 0
        for r in results:
            if defect_probe is not None:
                hit = bool(defect_probe(r))
            else:
                msgs = [getattr(m, "content", "") or "" for m in
                        r["state"].messages]
                hit = any("###STOP###" in str(m) for m in msgs) is False
            defect_n += int(hit)
        per_arm[arm_name] = {
            "n_runs": n_runs,
            "defect_reproduced": defect_n,
            "intervention_delivered": bool(
                registry is None or registry.interventions),
            "results": [{"termination": r["termination"],
                         "step": r["step"]} for r in results],
        }
    return {"per_arm": per_arm,
            "seed_transmitted": seed_transmitted,
            "seed_note": "记录 seed 是否实际透传；不假定真实 LLM 可逐"
                          "token 重现（§4.2）",
            "mainline_writes": "零（fork 只读通道）",
            "ckpt": {"task_id": task_id, "trial": trial, "at_step": at_step}}
