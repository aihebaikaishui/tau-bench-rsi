"""M4-4 Failure Bank 工程测试（Schema/链/冻结集/M5 门/无回写）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab.m4_failurebank.bank import (  # noqa: E402
    BankError,
    FailureBank,
)


def _case(case_id="c1", task_id="27", validation="supported",
          attribution=None):
    return {
        "case_id": case_id, "run_id": "r", "task_id": task_id, "trial": 0,
        "config_version": "v1", "trace_version": "m0-4/1",
        "trace_sha256": "a" * 64, "official_reward": 0.0,
        "dimension_verdicts": {"D1": "FAIL"},
        "defect_ids": ["d1"], "first_error": "ev-5-assistant",
        "propagation": ["ev-5-assistant", "d1"],
        "attribution_candidates": attribution or
        [{"code": "T3", "component": "工具参数"}],
        "evidence_refs": ["ev-5-assistant",
                          "experiments/m4-gold/packages_full/x.json"],
        "counter_evidence": [], "intervention_records": [],
        "validation_status": validation, "responsibility": "agent",
    }


def _cluster(cid="cl1", validation="supported", priority="P1",
             members=("c1",), status_of=None):
    return {
        "cluster_id": cid, "source_cases": list(members),
        "good_controls": ["g1"], "counter_examples": [],
        "common_mechanism": "参数不校验直接写",
        "impact_scope": "retail write tools",
        # 分母口径=source_cases（M91-2：异分母须 denominator_note）
        "frequency": {"numerator": len(members), "denominator": len(members)},
        "primary_cause": "T3", "secondary_causes": [],
        "validation_status": validation,
        "validated_members": list(members) if validation == "supported" else [],
        "target_component": "工具参数",
        "suggested_improvement": "参数 schema 校验",
        "priority": priority,
    }


@pytest.fixture
def bank(tmp_path):
    return FailureBank(tmp_path / "bank")


# ---- Schema 校验 --------------------------------------------------------------

def test_schema_missing_fields_rejected(bank):
    c = _case()
    del c["official_reward"]
    with pytest.raises(BankError, match="缺必填字段"):
        bank.add_case(c)
    c2 = _case()
    c2["validation_status"] = "maybe"
    with pytest.raises(BankError, match="validation_status 非法"):
        bank.add_case(c2)
    cl = _cluster()
    cl["frequency"] = {"numerator": 1}   # 缺分母
    bank.add_case(_case())
    with pytest.raises(BankError, match="分母"):
        bank.add_cluster(cl)
    # 异分母（跨簇池口径）必须显式 denominator_note——正例（M91-2 逃生口）
    cl2 = _cluster("cl-note")
    cl2["frequency"] = {"numerator": 2, "denominator": 33,
                        "denominator_note": "分母=E4 候选池 33 例（非簇内"
                                            "来源案例数）"}   # 合法异口径
    bank.add_cluster(cl2)  # 通过


# ---- append-only + hash 链 ----------------------------------------------------

def test_append_only_and_tamper_detection(bank):
    bank.add_case(_case("c1"))
    bank.add_case(_case("c2", task_id="82"))
    assert len(bank.load_cases()) == 2
    # case_id 重复 → 拒（不可覆盖：更新须新版本条目）
    with pytest.raises(BankError, match="重复"):
        bank.add_case(_case("c1"))
    # 篡改历史行 → 链断拒读
    lines = bank.cases_path.read_text().splitlines()
    rec = json.loads(lines[0])
    rec["official_reward"] = 1.0
    lines[0] = json.dumps(rec, ensure_ascii=False)
    bank.cases_path.write_text("\n".join(lines) + "\n")
    with pytest.raises(BankError, match="hash 链断裂|篡改"):
        bank.load_cases()
    # 删除历史行 → 链断（prev_sha 不连续）
    bank2 = FailureBank(bank.root)
    raw = [l for l in bank2.cases_path.read_text().splitlines() if l.strip()]
    bank2.cases_path.write_text(raw[-1] + "\n")
    with pytest.raises(BankError):
        bank2.load_cases()


# ---- 冻结集硬断言 ---------------------------------------------------------------

def test_frozen_set_rejected(bank):
    frozen = next(iter(bank.frozen_ids))
    assert frozen  # 冻结集已装载
    with pytest.raises(BankError, match="冻结集"):
        bank.add_case(_case(task_id=frozen))
    # 簇级 source_cases 同样拦截（经案例级冻结断言）


# ---- M5 准入门 ------------------------------------------------------------------

def test_m5_queue_filters_unverified(bank):
    bank.add_case(_case("c1", validation="supported"))
    bank.add_case(_case("c2", task_id="7", validation="inconclusive"))
    bank.add_cluster(_cluster("cl-supported", validation="supported",
                              members=("c1",)))
    bank.add_cluster(_cluster("cl-unverified", validation="unverified",
                              members=("c2",)))
    bank.add_cluster(_cluster("cl-refuted", validation="refuted",
                              members=("c1",)))
    q = bank.m5_queue()
    ids = {c["cluster_id"] for c in q}
    assert ids == {"cl-supported"}     # 只有 supported 进队列
    # 豁免不可绕过：无理由即拒
    with pytest.raises(BankError, match="豁免必须带理由"):
        bank.m5_queue(waive_unverified=["cl-unverified"])
    # 带理由豁免 → 进队列 + 留档
    q2 = bank.m5_queue(waive_unverified=["cl-unverified"],
                       waiver_reason="人工决策：严重且需优先复核")
    ids2 = {c["cluster_id"] for c in q2}
    assert "cl-unverified" in ids2 and "cl-refuted" not in ids2  # refuted 永不进
    waivers = [json.loads(l) for l in
               bank.waiver_log.read_text().splitlines() if l.strip()]
    assert len(waivers) == 1 and waivers[0]["reason"]


# ---- 查询索引 ------------------------------------------------------------------

def test_query_index(bank):
    bank.add_case(_case("c1", task_id="27",
                        attribution=[{"code": "T3",
                                      "component": "工具参数"}]))
    bank.add_case(_case("c2", task_id="82",
                        validation="inconclusive",
                        attribution=[{"code": "C1",
                                      "component": "Context"}]))
    assert len(bank.query(task_id="27")) == 1
    assert len(bank.query(cause="C1")) == 1
    assert len(bank.query(validation="inconclusive")) == 1
    bank.add_cluster(_cluster("cl1", validation="supported",
                              members=("c1",)))
    assert len(bank.query(component="工具参数")) == 1
    assert len(bank.query(priority="P1")) == 1


# ---- 无 prompt 回写路径（隔离断言）----------------------------------------------

def test_no_prompt_writeback_path():
    """失败库不写回 prompt：机制层证明——bank 模块源码不含任何 agent
    prompt 回写面（addendum/system prompt/prompt 文件路径），且公开 API
    无 to_prompt 类序列化。"""
    src = Path(REPO_ROOT / "src/retail_lab/m4_failurebank/bank.py"
               ).read_text(encoding="utf-8")
    for forbidden in ("addendum", "system_prompt", "prompt_path",
                      "to_prompt", "write_prompt", "RETAIL_TRACE_V2"):
        assert forbidden not in src, f"失败库出现 prompt 回写面: {forbidden}"
    import retail_lab.m4_failurebank as fb  # noqa: E402
    for name in dir(fb):
        assert "prompt" not in name.lower()


# ---- M91-2（复核 91）：impact_scope 与 source_cases 两口径区分 ----------------

def test_m91_2_impact_scope_vs_source_cases_two_calibers(bank):
    """正例：impact_scope（机制影响面，task 集）可含来源案例任务之外的
    任务——与 source_cases（来源案例集，分母）是两个口径，互不推导。"""
    bank.add_case(_case("c1", task_id="27"))
    cl = _cluster("cl1", validation="supported", members=("c1",))
    cl["impact_scope"] = {"tasks": ["27", "5", "55"],   # 机制适用面 > 来源面
                          "note": "同机制可影响的任务集（外推声明）"}
    bank.add_cluster(cl)  # 合法：两口径允许不同，非错误
    loaded = bank.load_clusters()[0]
    assert loaded["source_cases"] == ["c1"]
    assert set(loaded["impact_scope"]["tasks"]) >= {"27", "5", "55"}


def test_m91_2_source_cases_is_the_denominator_source(bank):
    """反例（口径锚定）：frequency 分母必须对齐 source_cases（来源案例集）
    而非 impact_scope——错配分母被拒绝。"""
    bank.add_case(_case("c1", task_id="27"))
    cl = _cluster("cl1", validation="supported", members=("c1",))
    cl["frequency"] = {"numerator": 1, "denominator": 3}  # 3≠len(source)=1
    with pytest.raises(BankError, match="分母"):
        bank.add_cluster(cl)


def test_m91_2_schema_comment_documents_two_calibers():
    """口径区分写进 schema 注释（文档性断言：两口径的区分说明在案）。"""
    src = Path(REPO_ROOT / "src/retail_lab/m4_failurebank/bank.py"
               ).read_text(encoding="utf-8")
    assert "两个口径" in src
    assert "source_cases = 来源案例集" in src
    assert "impact_scope = 机制影响面" in src
    assert "外推" in src
