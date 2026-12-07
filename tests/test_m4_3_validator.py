"""M4-3 Validator 工程测试（状态引擎四态 + G0/G1/G2 支架 + 入账/上界）。

零付费：假模型 + 本地 ck。
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab.m4_validator.status import (  # noqa: E402
    ArmResult,
    CauseStatus,
    PreregSpec,
    determine_status,
)
from retail_lab.m4_validator.experiment import (  # noqa: E402
    CostRecordingAgent,
    conservative_bound,
    run_controlled,
)

from retail_lab.budget import BudgetExceeded, BudgetLedger  # noqa: E402
from retail_lab.sim_runtime import (  # noqa: E402
    CheckpointStore,
    FakeUserSim,
    run_sim,
)


def _arm(name, n, reproduced, delivered=True):
    return ArmResult(arm=name, n_runs=n, defect_reproduced=reproduced,
                     intervention_delivered=delivered)


# ---- 状态引擎四态 -------------------------------------------------------------

def test_status_supported():
    g0, g1 = _arm("G0", 3, 3), _arm("G1", 3, 0)
    spec = PreregSpec(min_n=3, min_effect=0.5, noise_margin=0.0)
    out = determine_status(g0, g1, None, spec)
    assert out["status"] == CauseStatus.SUPPORTED
    assert out["effect"] == 1.0


def test_status_refuted():
    g0, g1 = _arm("G0", 3, 2), _arm("G1", 3, 2)   # 无改善
    spec = PreregSpec(min_n=3, min_effect=0.5, noise_margin=0.0)
    out = determine_status(g0, g1, None, spec)
    assert out["status"] == CauseStatus.REFUTED  # 与预测明确矛盾


def test_status_inconclusive_paths():
    spec = PreregSpec(min_n=3, min_effect=0.5, noise_margin=0.0)
    # ① 干预未送达
    out = determine_status(_arm("G0", 3, 3), _arm("G1", 3, 1,
                                                   delivered=False),
                            None, spec)
    assert out["status"] == CauseStatus.INCONCLUSIVE
    assert "干预未送达" in out["reasons"]
    # ② 样本不足
    out2 = determine_status(_arm("G0", 1, 1), _arm("G1", 2, 0), None, spec)
    assert out2["status"] == CauseStatus.INCONCLUSIVE
    assert any("样本不足" in r for r in out2["reasons"])
    # ③ 控制不充分
    out3 = determine_status(_arm("G0", 3, 3), _arm("G1", 3, 0), None, spec,
                            control_valid=False)
    assert out3["status"] == CauseStatus.INCONCLUSIVE
    assert any("控制不充分" in r for r in out3["reasons"])
    # ④ 不稳定区间（改善介于噪声与最小效应之间）
    out4 = determine_status(_arm("G0", 3, 3), _arm("G1", 3, 2), None,
                            PreregSpec(min_n=3, min_effect=0.5,
                                       noise_margin=0.1))
    assert out4["status"] == CauseStatus.INCONCLUSIVE


def test_status_negative_control_note():
    g0, g1, g2 = _arm("G0", 3, 3), _arm("G1", 3, 0), _arm("G2", 3, 0)
    out = determine_status(g0, g1, g2,
                           PreregSpec(min_n=3, min_effect=0.5))
    assert out["status"] == CauseStatus.SUPPORTED
    assert any("对照有效性存疑" in r for r in out["reasons"])  # G2 未达基线


def test_status_local_and_endtoend_separate():
    """局部支持与端到端支持分开：局部 SUPPORTED、端到端 INCONCLUSIVE
    并存是合法状态组合（引擎按各自调用判定）。"""
    g0, g1 = _arm("G0", 3, 3), _arm("G1", 3, 0)
    spec = PreregSpec(min_n=3, min_effect=0.5)
    local = determine_status(g0, g1, None, spec)
    # 端到端：reward 口径样本不足 → INCONCLUSIVE
    e0 = ArmResult("G0", 3, 3)
    e1 = ArmResult("G1", 1, 1)   # n=1 < min_n
    endtoend = determine_status(e0, e1, None, spec)
    assert local["status"] == CauseStatus.SUPPORTED
    assert endtoend["status"] == CauseStatus.INCONCLUSIVE


# ---- 保守费用上界 ---------------------------------------------------------------

def test_conservative_bound():
    b = conservative_bound(n_arms=3, n_runs=3, max_steps=6,
                            per_call_upper_usd=0.05)
    assert b["bound_usd"] == round(3 * 3 * 6 * 0.05, 6)
    assert "软闸" in b["note"] and "p99" in b["formula"]


# ---- G0/G1/G2 支架（假模型 + 本地 ck） -------------------------------------------

def _agent(stateless_reply="done"):
    def fake(**kw):
        from tau2.data_model.message import AssistantMessage  # noqa: PLC0415
        return AssistantMessage(role="assistant", content=stateless_reply,
                                usage={"prompt_tokens": 1},
                                generation_time_seconds=0.1, cost=0.01)

    from unittest.mock import patch  # noqa: PLC0415

    class _A:
        def __init__(self):
            from retail_lab.agents.features import load_feature_config  # noqa: PLC0415
            import retail_lab.agents as am  # noqa: PLC0415
            self._patch = patch("retail_lab.agents.generate", fake)
            self._patch.start()
            from tau2.data_model.message import UserMessage  # noqa: PLC0415
            a = am.EnhancedLLMAgent(
                tools=[SimpleNamespace(name="get_order_details")],
                domain_policy="policy", llm="fake/model",
                llm_args={"max_tokens": 64},
                feature_config=load_feature_config("B0"))
            a.task_id = "3"
            self._inner = a

        def __getattr__(self, name):
            return getattr(self._inner, name)

    return _A()


@pytest.fixture
def ck_dir(tmp_path):
    """主线：跑 1 步落 ck（假模型零付费）。"""
    agent = _agent()
    store = CheckpointStore(tmp_path / "ck", "3", 0)
    from tau2.domains.retail.environment import get_environment  # noqa: PLC0415
    run_sim(agent, FakeUserSim(["hi", "###STOP###"]), get_environment(),
            max_steps=1, ck=store)
    store.set_phase("ckpt_pending")
    return tmp_path / "ck"


def test_run_controlled_three_arms(ck_dir):
    from retail_lab.agents.interventions import InterventionRegistry  # noqa: E402

    g1_reg = InterventionRegistry({"task_id": "3", "trial": -1,
                                   "interventions": [
                                       {"step": 2,
                                        "kind": "context_inject",
                                        "text": "ORACLE hint"}]})
    g2_reg = InterventionRegistry({"task_id": "3", "trial": -1,
                                   "interventions": [
                                       {"step": 2,
                                        "kind": "context_inject",
                                        "text": "matched-length filler"}]})
    out = run_controlled(
        ck_dir, "3", 0, at_step=1, agent_factory=_agent,
        user_sim=FakeUserSim(["hi", "###STOP###"]), max_steps=3,
        arms={"G0": None, "G1": g1_reg, "G2": g2_reg}, n_runs=1,
        seed_transmitted=None)
    assert set(out["per_arm"]) == {"G0", "G1", "G2"}
    assert out["per_arm"]["G0"]["n_runs"] == 1
    assert out["per_arm"]["G1"]["intervention_delivered"] is True
    assert out["mainline_writes"].startswith("零")
    # 主线 ck 未被 fork 写入（隔离断言）
    store = CheckpointStore(ck_dir, "3", 0)
    assert store.phase() == "ckpt_pending"


def test_cost_recording_agent_records_per_call():
    """门禁⑤：逐调用入账——生成完成后 record（延迟入账修复的机械证明）。"""
    ledger = BudgetLedger(hard_cap_usd=10.0)
    inner = _agent()
    rec = CostRecordingAgent(inner, ledger)
    from tau2.data_model.message import UserMessage  # noqa: PLC0415

    state = rec.get_init_state()
    rec.generate_next_message(UserMessage(role="user", content="hi"), state)
    assert abs(ledger.spent - 0.01) < 1e-9  # 消息 cost 0.01 已入账


def test_cost_recording_agent_budget_gate():
    """超限时调用前拒发（支架 + BudgetLedger 组合行为）。"""
    ledger = BudgetLedger(hard_cap_usd=0.005)
    rec = CostRecordingAgent(_agent(), ledger)
    from tau2.data_model.message import UserMessage  # noqa: PLC0415

    state = rec.get_init_state()
    with pytest.raises(BudgetExceeded):
        run_sim(rec, FakeUserSim(["hi", "###STOP###"]),
                SimpleNamespace(), max_steps=1,
                budget=ledger, call_estimate_usd=0.02)
