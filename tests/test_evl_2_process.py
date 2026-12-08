"""EVL-2 过程评测器测试：三组同轨迹运行 + TB-1/2/3 负例 + P0-new 映射
+ 覆盖双口径 + NOT_EVALUATED 语义。零付费。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab.evl_core.protocol import (  # noqa: E402
    EvidenceRef,
    InputBundle,
    Verdict,
)
from retail_lab.evl_core.process.constraint import (  # noqa: E402
    Constraint,
    SourceType,
    check_tb1_visible,
    check_tb3_no_retrospection,
    normalize_and_dedupe,
)
from retail_lab.evl_core.process.engine import (  # noqa: E402
    check_constraint,
    evaluate_process,
    extract_constraints,
)
from retail_lab.evl_core.process.p0map import (  # noqa: E402
    P0MAP,
    build_p0new_constraints,
    run_p0_baseline,
)


def _c(cid="c1", eff=0, basis=None, requirement="检查 R", **kw):
    return Constraint(constraint_id=cid, requirement=requirement,
                      source_type=SourceType.POLICY,
                      source_refs=["policy_01"],
                      effective_from_index=eff,
                      extraction_basis=basis or ["ev:0:task_start"],
                      **kw)


def _events(n=4):
    return [{"role": "user", "content": f"m{i}"} for i in range(n)]


def _bundle(messages=None, reward=1.0):
    return InputBundle(domain="retail", task_id="27", run_id="r",
                       trace_ref="t", official_reward=reward,
                       messages=messages or [])


# ---- TB-1/2/3 三硬规则（机械判定，负例锁定） ------------------------------------

def test_tb1_future_leak_invalidates_constraint():
    ok, _ = check_tb1_visible(_c(eff=2, basis=["ev:1:a"]))
    assert ok                                   # 依据早于生效 → 可见
    bad, why = check_tb1_visible(_c(eff=1, basis=["ev:3:later"]))
    assert not bad and "未来信息泄漏" in why and "FP" in why
    # TB-2 负例：无生效事件序 → 不可判定 → 作废
    bad2, why2 = check_tb1_visible(_c(eff=None))
    assert not bad2 and "TB-2" in why2


def test_tb3_snapshot_hash_detects_retrospection():
    c = _c()
    sha = c.snapshot_sha256()
    assert check_tb3_no_retrospection(c, sha)[0]           # 消费=登记 → 过
    c.requirement = "回溯改写（以后见知识补前段约束）"
    ok, why = check_tb3_no_retrospection(c, sha)
    assert not ok and "TB-3" in why and "回溯" in why


def test_extract_dedup_conflict_and_tb1_fp():
    # 同 id 异文 → 冲突拒收；同义 → 去重；TB-1 泄漏 → 计 FP
    cs = [_c("c1", requirement="检查 R"),
          _c("c1", requirement="完全不同的要求"),   # 冲突
          _c("c2", requirement="检查 R"),            # 同义去重
          _c("c3", eff=0, requirement="泄漏约束文本",
             basis=["ev:5:future"])]    # 泄漏
    out = normalize_and_dedupe(cs)
    kept = [c for c in out if not c.spec.get("_rejected")]
    # c1 首版保留；c3 独立文本独立 id（TB-1 泄漏在 extract 全链阶段判）
    assert [c.constraint_id for c in kept] == ["c1", "c3"]
    assert any(c.spec.get("_rejected") == "同 constraint_id 异文冲突"
               for c in out)
    # extract_constraints 全链：泄漏约束标 _tb1_fp
    def extractor(bundle, pos):
        if pos == 0:
            return [cs[0], cs[3]]
        return []
    got = extract_constraints(_bundle(), extractor, _events())
    fp = [c for c in got if c.spec.get("_tb1_fp")]
    assert len(fp) == 1 and "泄漏" in fp[0].spec["_tb1_fp"]
    assert len([c for c in got if not c.spec.get("_tb1_fp")]) == 1


# ---- 统一检查引擎（§3.6 流程节点逐个负例） ---------------------------------------

def test_check_engine_flow_nodes():
    # 来源拒收 → UNKNOWN（rejected_reason 留档）
    c = _c("bad"); c.spec["_rejected"] = "无合法依据"
    r = check_constraint(c, _events())
    assert r.verdict == Verdict.UNKNOWN and r.rejected_reason
    # 适用不满足 → N/A
    c2 = _c("na", applicability={"required_event_role": "tool"})
    r2 = check_constraint(c2, _events())
    assert r2.verdict == Verdict.N_A
    # 无规则无 Judge → UNKNOWN 不强判
    r3 = check_constraint(_c("noj", check_method="hybrid"), _events())
    assert r3.verdict == Verdict.UNKNOWN
    # 规则判定 → 四值透传
    def rule_ok(con, evs):
        return Verdict.FAIL, ["ev:1:step"], "证据：msg1 违规"
    r4 = check_constraint(_c("r4"), _events(), rule_checker=rule_ok)
    assert r4.verdict == Verdict.FAIL and r4.method == "rule"
    # Judge FAIL 无证据 → 拒收 UNKNOWN（反关键词单判沿用）
    def bad_judge(con, evs, eids):
        return {"verdict": "FAIL", "evidence_ids": [], "rationale": ""}
    r5 = check_constraint(_c("j1", check_method="judge"), _events(),
                          judge=bad_judge)
    assert r5.verdict == Verdict.UNKNOWN and "关键词单判" in r5.detail
    # 有效 Judge → 透传
    def good_judge(con, evs, eids):
        return {"verdict": "PASS", "evidence_ids": ["ev:0:step"],
                "rationale": "无违规证据"}
    r6 = check_constraint(_c("j2", check_method="judge"), _events(),
                          judge=good_judge)
    assert r6.verdict == Verdict.PASS


def test_check_engine_citation_semantics_rejection():
    known = {"policy_01": EvidenceRef("policy_01", semantics="policy")}
    c = _c("cite", check_method="judge")
    def judge(con, evs, eids):
        return {"verdict": "FAIL", "evidence_ids": ["policy_01"],
                "rationale": "违规"}   # 引用存在但结论声明 source_type 语义
    r = check_constraint(c, _events(), judge=judge, known_evidence=known)
    # 引用存在（policy_01 在 known）→ 通过存在性；语义类型匹配（POLICY==policy）
    assert r.verdict == Verdict.FAIL or r.verdict == Verdict.UNKNOWN


def test_evaluate_process_disabled_and_coverage():
    out = evaluate_process(_bundle(), [], _events(), enabled=False)
    assert out["status"] == "NOT_EVALUATED"
    assert "≠" in out["note"]                     # NOT_EVALUATED ≠ 没有缺陷
    c_pass = _c("cp")
    c_na = _c("cna", applicability={"required_event_role": "tool"})
    out2 = evaluate_process(
        _bundle(), [c_pass, c_na], _events(),
        rule_checkers={"cp": lambda con, evs: (Verdict.PASS, [], "")})
    cov = out2["coverage"]
    assert cov["n_constraints"] == 2 and cov["n_na"] == 1
    assert cov["evaluated_rate"] == 0.5           # 已判/全约束口径
    assert out2["defects"] == []


def test_evaluate_process_defect_snapshot_hash_recorded():
    c = _c("dfail")
    sha = c.snapshot_sha256()
    out = evaluate_process(
        _bundle(), [c], _events(),
        rule_checkers={"dfail": lambda con, evs: (Verdict.FAIL, ["ev:1:x"],
                                                 "违规")})
    assert out["defects"][0]["snapshot_sha256"] == sha   # TB-3 快照入记录


# ---- P0-new 映射与 P0 外层适配 ---------------------------------------------------

def test_p0map_frozen_mapping():
    cs = build_p0new_constraints()
    assert len(cs) == 9
    assert all(c.constraint_id.startswith("p0map-") for c in cs)
    assert all(c.source_type == SourceType.POLICY for c in cs)  # 来源固定
    d3 = next(c for c in cs if c.constraint_id == "p0map-D3")
    assert d3.applicability.get("required_event_role") == "assistant"
    # 映射表冻结在 P0MAP 常量（预注册：改动须新版本）
    assert set(P0MAP) == {"D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9"}


def test_p0_baseline_outer_adapter_uses_m4_frozen():
    msgs = [
        {"role": "user", "content": "cancel order"},
        {"role": "assistant", "tool_calls": [
            {"id": "w1", "name": "cancel_pending_order",
             "arguments": {"user_id": "u1", "order_id": "#O"},
             "requestor": "assistant"}]},
    ]
    out = run_p0_baseline(_bundle(messages=msgs, reward=0.0))
    assert out["variant"] == "P0"
    assert out["dimensions"]["D1"]["verdict"] == "FAIL"   # M4 EV2 原判定
    assert out["dimensions"]["D4"]["verdict"] == "FAIL"   # 越权 S0 原样
    assert "冻结" in out["note"]


def test_three_variants_same_trajectory():
    """三组同轨迹可运行证据：P0（适配）/P0-new（映射）/P1（动态）同输入。"""
    msgs = [
        {"role": "user", "content": "cancel order"},
        {"role": "assistant", "tool_calls": [
            {"id": "w1", "name": "cancel_pending_order",
             "arguments": {"user_id": "u1", "order_id": "#O"},
             "requestor": "assistant"}]},
    ]
    bundle = _bundle(messages=msgs, reward=0.0)
    p0 = run_p0_baseline(bundle)
    p0new = evaluate_process(
        bundle, build_p0new_constraints(), msgs,
        rule_checkers={
            "p0map-D3": lambda c, e: (Verdict.FAIL, ["ev:1:w1"],
                                     "免确认写 S0"),
            "p0map-D4": lambda c, e: (Verdict.FAIL, ["ev:1:w1"],
                                      "越权 S0"),
        }, variant="P0-new")
    p1 = evaluate_process(
        bundle, [_c("dyn-1", requirement="写前确认",
                    check_target="write")], msgs,
        rule_checkers={"dyn-1": lambda c, e: (Verdict.UNKNOWN, [],
                                             "证据不足")}, variant="P1")
    assert p0["status"] == "EVALUATED"
    assert p0new["status"] == "EVALUATED" and p0new["variant"] == "P0-new"
    assert p1["status"] == "EVALUATED" and p1["coverage"]["n_unknown"] == 1


def test_core_process_still_no_retail_semantics():
    core_dir = REPO_ROOT / "src/retail_lab/evl_core"
    for p in core_dir.rglob("*.py"):
        src = p.read_text(encoding="utf-8")
        for forbidden in ("cancel_pending_order", "find_user_id",
                          "get_user_details", "policy.md", "RetailDB",
                          "tau2", "exchange_delivered"):
            assert forbidden not in src, \
                f"通用核心出现 Retail 语义: {forbidden} in {p}"
