"""EVL-3 工程支持测试：P0 事件级适配（正反）+ E3 盲装构造保证 + E4 统计。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab.evl_core.support.p0_event import (  # noqa: E402
    attach_p0_evidence,
    p0_claims_to_event_level,
)
from retail_lab.evl_core.support.e3_load import (  # noqa: E402
    assert_blind_package,
    load_gold_constraints,
)
from retail_lab.evl_core.support.e4_stats import (  # noqa: E402
    reevaluation_flip_rate,
    task_level_pass_k,
)


def _p0_result(d4_fail=False, with_ev=False):
    dims = {"D1": {"verdict": "PASS"}, "D5": {"verdict": "FAIL"}
             if d4_fail else {"verdict": "PASS"}}
    if d4_fail:
        dims["D4"] = {"verdict": "FAIL"}
        if with_ev:
            dims["D4"]["evidence"] = ["msg:21"]
    return {"variant": "P0", "dimensions": dims, "note": "冻结基线"}


# ---- P0 事件级适配 ------------------------------------------------------------

def test_p0_event_claims_with_position():
    """正例：D4 FAIL 带确定性子判据证据 → 事件级主张有位置（msg:21）。"""
    out = p0_claims_to_event_level(_p0_result(d4_fail=True, with_ev=True),
                                   [])
    claims = out["claims"]
    d4 = next(c for c in claims if c["dim"] == "D4")
    assert d4["event_refs"] == ["msg:21"] and d4["has_position"] is True
    # P0 原判定不被改编（original 原样保留可审计）
    assert out["original"]["dimensions"]["D4"]["verdict"] == "FAIL"
    assert "不改编" in out["adapter"]


def test_p0_event_claims_without_position_no_fabrication():
    """反例：Judge 型 FAIL 无事件证据 → has_position=False，不虚构位置。"""
    out = p0_claims_to_event_level(_p0_result(d4_fail=True), [])
    d4 = next(c for c in out["claims"] if c["dim"] == "D4")
    assert d4["has_position"] is False and d4["event_refs"] == []
    assert "无事件位置" in d4["position_note"]   # 不虚构位置：如实标注
    # PASS 维度不产主张
    assert all(c["verdict"] == "FAIL" for c in out["claims"])


def test_p0_attach_evidence_no_new_verdict():
    """attach_p0_evidence 只挂证据不造判定：PASS 维度不因此变 FAIL。"""
    res = _p0_result()
    attach_p0_evidence(res, {"D1": ["msg:3"]})
    assert res["dimensions"]["D1"]["verdict"] == "PASS"   # 判定不动
    assert res["dimensions"]["D1"]["evidence"] == ["msg:3"]


# ---- E3 金标装载：构造级不泄位置 ------------------------------------------------

def test_e3_load_strips_position_fields(tmp_path):
    """金标单元带违规位置字段 → 装载时剥离，A 组包零位置/标签。"""
    gold = [{"unit_id": "g1", "requirement": "写前须核验身份",
             "applicability": {}, "severity": "S0",
             "violation_event": "ev-21-assistant",     # 泄漏字段——须被剥离
             "label": "FAIL"},
            {"unit_id": "g2", "requirement": "金额须与回执一致"}]
    p = tmp_path / "gold.json"
    p.write_text(json.dumps(gold, ensure_ascii=False))
    cs = load_gold_constraints(p)
    assert len(cs) == 2
    for c in cs:
        blob = json.dumps(c.__dict__, ensure_ascii=False)
        for forbidden in ("violation_event", "label", "ev-21"):
            assert forbidden not in blob
    assert_blind_package(cs)   # 批量断言通过


def test_e3_load_rejects_injected_position(tmp_path):
    """反例：绕过装载直接注入位置字段 → 构造级拒绝（不可能忘过滤）。"""
    gold = [{"unit_id": "g1", "requirement": "R",
             "location": "ev-5-assistant"}]            # 装载时剥离
    p = tmp_path / "gold2.json"
    p.write_text(json.dumps(gold))
    cs = load_gold_constraints(p)
    # 但若有人事后塞位置进 spec → 断言拒绝
    cs[0].spec["violation_event"] = "ev-9"
    with pytest.raises(ValueError, match="泄漏"):
        assert_blind_package(cs)


# ---- E4 统计 ---------------------------------------------------------------------

def test_reevaluation_flip_rate():
    r1 = [{"key": "a", "verdict": "FAIL"}, {"key": "b", "verdict": "PASS"}]
    r2 = [{"key": "a", "verdict": "FAIL"}, {"key": "b", "verdict": "FAIL"}]
    out = reevaluation_flip_rate([r1, r2])
    assert out["n_cases"] == 2 and out["n_flipped"] == 1
    assert out["flip_rate"] == 0.5
    assert out["flipped_cases"][0]["key"] == "b"
    assert out["flipped_cases"][0]["verdicts"] == ["PASS", "FAIL"]
    assert out["n_repeats"] == 2
    # 全稳定 → 0 翻转
    out2 = reevaluation_flip_rate([r1, r1])
    assert out2["n_flipped"] == 0 and out2["flip_rate"] == 0.0


def test_task_level_pass_k_aggregation():
    runs_ok = [{"official_reward": 1.0}] * 3
    runs_fl = [{"official_reward": 1.0}, {"official_reward": 1.0},
               {"official_reward": 0.0}]
    runs_ab = [{"official_reward": 1.0}, {"official_reward": None},
               {"official_reward": 1.0}]
    out = task_level_pass_k({"t1": runs_ok, "t2": runs_fl,
                             "t3": runs_ab}, k=3)
    assert out["mean_pass_k"] == 1 / 3          # 1/3 任务全成
    assert out["n_aborted_tasks"] == 1          # 异常任务分母透明
    assert out["per_task"]["t2"]["pass_k"] == 0.0
    assert "pass@k" in out["note"]               # 区分声明在案
