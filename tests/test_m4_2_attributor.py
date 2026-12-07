"""M4-2 Attributor 工程测试（正负例：首错候选/多标签/反证/组件映射/
范围控制/契约校验）。全零付费假 LLM fixture。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retail_lab.m4_attributor.codes import (  # noqa: E402
    component_of,
    rank_priority,
    validate_codes,
)
from retail_lab.m4_attributor.event_index import EventIndex  # noqa: E402
from retail_lab.m4_attributor.output import (  # noqa: E402
    ATTR_PROMPT_VERSION,
    AttributionOutput,
    CrossTrajectoryRetriever,
    FirstErrorCandidate,
    LLMAttributor,
    RetrievalScopeError,
)


def _v1():
    return [
        {"record_kind": "message", "task_id": "3", "trial": 0, "turn_idx": 0,
         "role": "user", "content": "cancel order #O1", "tool_calls": None,
         "tool_call_id": None, "tool_error": None},
        {"record_kind": "message", "task_id": "3", "trial": 0, "turn_idx": 1,
         "role": "assistant", "content": "", "tool_calls": [
             {"id": "w1", "name": "cancel_pending_order",
              "arguments": {"order_id": "#O1"}, "requestor": "assistant"}],
         "tool_call_id": None, "tool_error": None},
        {"record_kind": "message", "task_id": "3", "trial": 0, "turn_idx": 2,
         "role": "tool", "content": "Error: order not found", "tool_calls": None,
         "tool_call_id": "w1", "tool_error": True},
        {"record_kind": "message", "task_id": "3", "trial": 0, "turn_idx": 3,
         "role": "assistant", "content": "your order is cancelled", "tool_calls":
         None, "tool_call_id": None, "tool_error": None},
    ]


# ---- 事件索引 ---------------------------------------------------------------

def test_event_index_ids_and_traceback():
    idx = EventIndex("3", 0).build_from_v1(_v1())
    ids = [e.event_id for e in idx.events]
    assert "msg:3:0:0" in ids and "tool-call:3:0:w1" in ids \
        and "tool-result:3:0:w1" in ids
    # 逆向追溯：tool-result 的因果链回指 tool-call 与 msg
    chain = idx.trace_back("tool-result:3:0:w1")
    assert "tool-call:3:0:w1" in chain and "msg:3:0:1" in chain
    # 事件 ID 撞键拒绝
    with pytest.raises(ValueError, match="撞键"):
        idx._add(type(idx.events[0])("msg:3:0:0", "message"))


# ---- 编码与优先级 ------------------------------------------------------------

def test_codes_schema_and_priority():
    assert len({c.code for c in []} ) == 0  # 占位避免 linter
    validate_codes(["C1", "T3", "V2", "M4", "O6"])
    with pytest.raises(ValueError):
        validate_codes(["X9"])
    # 优先级排序：C/T/V 在前，O 次之，M 最后
    assert rank_priority(["M4", "O3", "T3", "C1"]) == ["T3", "C1", "O3", "M4"]
    assert component_of("C2") == "RAG"
    assert component_of("V1") == "Policy Guard"


# ---- 归因输出契约 -------------------------------------------------------------

def _attr_out(primary="T3", secondaries=("V6",), pred="若修正参数，错误消失",
              candidates=1):
    return AttributionOutput(
        attribution_id="attr-1", defect_ids=["d1"], run_id="r",
        first_error_candidates=[
            FirstErrorCandidate("tool-call:3:0:w1", rank=i + 1)
            for i in range(candidates)],
        primary_cause=primary, secondary_causes=list(secondaries),
        supporting_evidence=["tool-result:3:0:w1"],
        counter_evidence=["msg:3:0:3"],
        confidence=0.6, falsifiable_prediction=pred,
        intervention_proposal="参数校验", versions={})


def test_attribution_output_contract_ok():
    out = _attr_out()
    out.validate()
    assert out.target_component == "工具参数"  # 组件映射候选
    assert out.versions["prompt"] == ATTR_PROMPT_VERSION


def test_attribution_contract_negative():
    # 缺可证伪预测 → 拒
    out = _attr_out(pred="")
    with pytest.raises(ValueError, match="falsifiable_prediction"):
        out.validate()
    # 非法编码 → 拒
    out2 = _attr_out(primary="X9")
    with pytest.raises(ValueError, match="未知归因编码"):
        out2.validate()
    # 候选空 → 拒（应 abstain+O6）
    out3 = _attr_out(candidates=0)
    with pytest.raises(ValueError, match="abstain"):
        out3.validate()
    # rank 不连续 → 拒
    out4 = _attr_out(candidates=2)
    out4.first_error_candidates[1].rank = 5
    with pytest.raises(ValueError, match="rank"):
        out4.validate()


def test_multi_label_primary_secondary_coexist():
    out = _attr_out(primary="T3", secondaries=["V6", "C1"])  # 多标签并存
    out.validate()
    assert out.primary_cause == "T3" and set(out.secondary_causes) == {"V6", "C1"}


# ---- LLM 归因层（假 fixture） -------------------------------------------------

def _fake_llm(index, defects):
    # 逆向：找到 error 回执 → 首错=tool-call（参数错误），次因=声称成功（V6）
    err = next(e for e in index.events if e.kind == "tool_result"
               and e.payload.get("error"))
    return {"attribution_id": "attr-f", "defect_ids": ["d1"], "run_id": "r",
            "first_error_candidates": [
                {"event_id": err.refs[0] if err.refs else err.event_id,
                 "rank": 1, "rationale": "error 回执为最早缺陷相关错误",
                 "evidence_refs": [err.event_id]}],
            "propagation_edges": [[err.event_id, "d1"]],
            "primary_cause": "T3", "secondary_causes": ["V6"],
            "supporting_evidence": [err.event_id],
            "counter_evidence": [], "confidence": 0.7,
            "falsifiable_prediction": "修正 order_id 参数后取消成功",
            "intervention_proposal": "E3 用参数干预复现"}


def test_llm_attributor_contract_and_prompt_version():
    idx = EventIndex("3", 0).build_from_v1(_v1())
    attr = LLMAttributor(_fake_llm)
    prompt = attr.make_prompt(idx, [{"defect_id": "d1"}])
    assert ATTR_PROMPT_VERSION in prompt and "不轻易归 M" in prompt \
        and "不可观察" in prompt
    out = attr.run(idx, [{"defect_id": "d1"}])
    assert out.primary_cause == "T3"
    assert out.first_error_candidates[0].event_id == "tool-call:3:0:w1"
    assert out.falsifiable_prediction
    # 反例：LLM 输出缺可证伪预测 → 契约抛错（不产出半成品归因）
    def bad_llm(i, d):
        return {**_fake_llm(i, d), "falsifiable_prediction": ""}
    with pytest.raises(ValueError, match="falsifiable_prediction"):
        LLMAttributor(bad_llm).run(idx, [{}])


# ---- 跨轨迹检索范围控制 -------------------------------------------------------

def test_retrieval_scope_control():
    r = CrossTrajectoryRetriever({"m4_dev30_traces", "m4_new_traces"})
    assert r.search("m4_dev30_traces", {"task_type": "operate"}) == []
    with pytest.raises(RetrievalScopeError, match="冻结禁区"):
        r.search("test50", {})
    with pytest.raises(RetrievalScopeError, match="未声明"):
        r.search("some_random_scope", {})
    with pytest.raises(RetrievalScopeError, match="冻结禁区"):
        CrossTrajectoryRetriever({"holdout18"})  # 构造即拒绝
    # 响应侧防线：loader 返回禁区数据 → 拒绝消费
    r2 = CrossTrajectoryRetriever(
        {"ok_scope"}, loader=lambda s, f: [{"_scope": "holdout18"}])
    with pytest.raises(RetrievalScopeError, match="loader 返回了禁区"):
        r2.search("ok_scope", {})


# ---- M4-2 收口（2026-12-07）：金标 evidence_id 空间 + fusion 适配 + M86-3 ----

def _package_evidence():
    """构造与金标包同形的 evidence 列表（ev-N-role）。"""
    return [
        {"evidence_id": "ev-1-user", "role": "user", "content": "cancel it"},
        {"evidence_id": "ev-2-assistant", "role": "assistant", "content": "",
         "tool_calls": [{"id": "w1", "name": "cancel_pending_order",
                         "arguments": {"order_id": "#O1"},
                         "requestor": "assistant"}]},
        {"evidence_id": "ev-3-system", "role": "system", "content": "ctx"},
        {"evidence_id": "ev-4-tool", "role": "tool",
         "content": "Error: order not found", "tool_call_id": "w1",
         "tool_error": True},
        {"evidence_id": "ev-5-assistant", "role": "assistant",
         "content": "your order is cancelled"},
    ]


def test_finalize_build_from_package_gold_id_space():
    """包索引：事件 ID = evidence_id（ev-N-role），逆向链可达调用事件。"""
    from retail_lab.m4_attributor.event_index import build_from_package
    idx = build_from_package(_package_evidence())
    ids = {e.event_id for e in idx.events}
    assert {"ev-1-user", "ev-2-assistant", "call:w1", "ev-4-tool",
            "ev-5-assistant"} <= ids
    chain = idx.trace_back("ev-4-tool")
    assert "call:w1" in chain  # 回执 → 调用 因果链


def test_finalize_anchor_fusion_defects():
    """fusion 缺陷（含 round-3 judge 升级 confirmed 缺陷）→ 归因输入对齐。"""
    from retail_lab.m4_attributor.event_index import (  # noqa: PLC0415
        anchor_defects, build_from_package,
    )
    from retail_lab.m4_evaluator.schema import (  # noqa: PLC0415
        Defect, DimensionId, Severity,
    )
    idx = build_from_package(_package_evidence())
    det = Defect("toolerr-w1", "r", "3", 0, call_id="w1",
                 dimension=DimensionId.D2, severity=Severity.S0,
                 confirmed=True, actual="error 回执", expected="成功")
    judge_s0 = Defect("judge-s0-D5", "r", "3", 0,
                      dimension=DimensionId.D5, severity=Severity.S0,
                      confirmed=True, actual="编造事实",
                      expected="无", evidence_refs=["ev-4-tool"])
    anchored = anchor_defects(idx, [det, judge_s0])
    assert anchored[0]["event_id"] == "call:w1"       # call_id → 事件 ID
    assert anchored[1]["confirmed"] is True           # round-3 升级缺陷
    assert anchored[1]["evidence_refs"] == ["ev-4-tool"]  # 金标 ID 空间


def test_finalize_gold_first_error_top1_top3():
    """Top-1/Top-3 标定口径：candidates 与金标 first_error_candidates 对齐。"""
    from retail_lab.m4_attributor.event_index import (  # noqa: PLC0415
        build_from_package, compare_first_error,
    )
    from retail_lab.m4_attributor.output import (  # noqa: PLC0415
        FirstErrorCandidate,
    )
    # 金标形态：{annotator: evidence_id|null}
    gold = {"Annotator-A": "ev-2-assistant", "Annotator-B": "ev-2-assistant",
            "Annotator-C": "ev-5-assistant", "Annotator-D": None}
    cands = [FirstErrorCandidate("ev-2-assistant", 1),
             FirstErrorCandidate("ev-5-assistant", 2),
             FirstErrorCandidate("call:w1", 3)]
    out = compare_first_error(cands, gold)
    assert out["n_annotated"] == 3  # null 标注不计入分母
    assert out["top1_hits"] == 2 and out["top1_rate"] == 2 / 3
    assert out["top3_hits"] == 3 and out["top3_rate"] == 1.0
    # 负例：金标不在候选内 → 0 命中
    out2 = compare_first_error(cands, {"A": "ev-99-user"})
    assert out2["top1_hits"] == 0 and out2["top3_hits"] == 0


def test_finalize_m86_3_judge_interface_compatibility():
    """M86-3 src 侧确认：evaluate→evaluate_majority 接口兼容性锁死。"""
    from retail_lab.m4_evaluator.judge import (  # noqa: PLC0415
        JudgeLayer, MajorityJudgeLayer,
    )
    calls = {"n": 0}

    def judge_fn(dim, msgs, eids):
        calls["n"] += 1
        return {"verdict": "PASS", "evidence_ids": ["E1"], "rationale": "ok"}

    single = JudgeLayer(judge_fn)
    assert single.evaluate("D5", [], ["E1"])["verdict"] == "PASS"
    n1 = calls["n"]
    maj = MajorityJudgeLayer(judge_fn, k=3)
    out = maj.evaluate_majority("D5", [], ["E1"])
    assert out["verdict"] == "PASS"
    assert calls["n"] == n1 + 3  # k=3 → 3 次调用（成本 ×k 如实）
    # evidence_ids 参数两个接口同签名（位置兼容 runner 侧切换）
    import inspect  # noqa: PLC0415
    assert list(inspect.signature(MajorityJudgeLayer.evaluate_majority)
                .parameters) == ["self", "dimension", "messages", "evidence_ids"]
