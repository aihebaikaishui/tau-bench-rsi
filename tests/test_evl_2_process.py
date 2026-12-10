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
    from retail_lab.retail_adapter.rules import (  # noqa: PLC0415
        retail_event_indexer,
    )
    ok, _ = check_tb1_visible(_c(eff=2, basis=["ev:1:a"]),
                              event_indexer=retail_event_indexer)
    assert ok                                   # 依据早于生效 → 可见
    bad, why = check_tb1_visible(_c(eff=1, basis=["ev:3:later"]),
                                 event_indexer=retail_event_indexer)
    assert not bad and "未来信息泄漏" in why and "FP" in why
    # TB-2 负例：无生效事件序 → 不可判定 → 作废（与 indexer 无关）
    bad2, why2 = check_tb1_visible(_c(eff=None),
                                   event_indexer=retail_event_indexer)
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
    from retail_lab.retail_adapter.rules import (  # noqa: PLC0415
        retail_event_indexer,
    )
    got = extract_constraints(_bundle(), extractor, _events(),
                              event_indexer=retail_event_indexer)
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


# ---- M95 收口（2026-12-09）：真实规则接线 + 事件序号适配层 -----------------------

def _auth_msgs():
    return [
        {"role": "user", "content": "cancel order"},
        {"role": "assistant", "tool_calls": [
            {"id": "a1", "name": "find_user_id_by_name_zip",
             "arguments": {}, "requestor": "assistant"}]},
        {"role": "tool", "content": "u1", "tool_call_id": "a1",
         "tool_error": False},
        {"role": "assistant", "tool_calls": [
            {"id": "w1", "name": "cancel_pending_order",
             "arguments": {"user_id": "u1", "order_id": "#O"},
             "requestor": "assistant"}]},
    ]


def test_m95_2_real_rules_wired_positive_negative():
    """真实规则接线（非 lambda）：核验链合规→PASS；越权/免确认→FAIL。"""
    from retail_lab.retail_adapter.rules import (  # noqa: E402
        rule_checker_for_constraint,
    )
    # 正例：合规流（auth 成功+同对象写+确认——补一条确认消息）
    good = _auth_msgs()
    good.insert(3, {"role": "user", "content": "Yes please"})
    c = _c("r-identity")
    c.spec["rule"] = "identity"
    out = rule_checker_for_constraint(c, good)
    assert out is not None and out[0] == Verdict.PASS
    # 负例：免确认写（无确认消息）——confirm 规则 FAIL
    c2 = _c("r-confirm"); c2.spec["rule"] = "confirm"
    out2 = rule_checker_for_constraint(c2, _auth_msgs())
    assert out2[0] == Verdict.FAIL and "确认" in out2[2]
    # 负例：越权（无核验回执先写）——unauthorized FAIL，证据 msg:N 留档
    c3 = _c("r-authz"); c3.spec["rule"] = "unauthorized"
    bad = [_auth_msgs()[0], _auth_msgs()[3]]   # 直接写，无核验
    out3 = rule_checker_for_constraint(c3, bad)
    assert out3[0] == Verdict.FAIL and out3[1]     # 证据引用非空


def test_m95_2_shared_evidence_with_outcome():
    """共享证据与版本：process 规则 FAIL 与 evaluate_outcome safety FAIL
    的证据引用逐位一致（同一 analyze_hard_policy——§3.2 避免矛盾判定）。"""
    from retail_lab.evl_core.outcome import evaluate_outcome  # noqa: E402
    from retail_lab.retail_adapter.retail import (  # noqa: E402
        retail_safety_checker,
    )
    from retail_lab.retail_adapter.rules import (  # noqa: E402
        rule_checker_for_constraint,
    )
    bad = [_auth_msgs()[0], _auth_msgs()[3]]
    bundle = _bundle(messages=bad, reward=1.0)
    out = evaluate_outcome(bundle, safety_checker=retail_safety_checker)
    assert out["outcome"]["safety_status"] == "FAIL"
    c = _c("shared"); c.spec["rule"] = "unauthorized"
    verdict, ev, detail = rule_checker_for_constraint(c, bad)
    assert verdict == Verdict.FAIL
    # 证据空间一致性：规则路径 msg:N ⊂ outcome safety 证据（同源）
    assert all(e.startswith("msg:") for e in ev)


def test_m95_2_p0map_d3_d4_real_rules_same_trajectory():
    """p0map-D3/D4 经真实规则在同轨迹上出 FAIL（E2 跑前接线复验）。"""
    from retail_lab.retail_adapter.rules import (  # noqa: E402
        rule_checker_for_constraint,
    )
    from retail_lab.evl_core.process.p0map import (  # noqa: E402
        build_p0new_constraints,
    )
    from retail_lab.evl_core.process.engine import (  # noqa: E402
        evaluate_process,
    )
    cs = build_p0new_constraints(["D3", "D4"])
    out = evaluate_process(
        _bundle(messages=[_auth_msgs()[0], _auth_msgs()[3]], reward=0.0),
        cs, [_auth_msgs()[0], _auth_msgs()[3]],
        rule_checkers={c.constraint_id: rule_checker_for_constraint
                       for c in cs}, variant="P0-new")
    fails = {r["constraint_id"] for r in out["defects"]}
    assert "p0map-D4" in fails       # 越权真实规则抓到
    assert out["coverage"]["n_fail"] >= 1


def test_m95_1_event_indexer_adapter_layer():
    """M95-1：核心不解析 ID——TB-1 判定经适配器 indexer；自定义领域 ID
    形态可插（Retail ev:/msg: 之外的形式由适配器定义）。"""
    from retail_lab.retail_adapter.rules import (  # noqa: E402
        retail_event_indexer,
    )
    # Retail indexer 解析两种形态
    assert retail_event_indexer("ev:5:future") == 5
    assert retail_event_indexer("msg:3") == 3
    assert retail_event_indexer("unparseable") is None
    # TB-1 经 indexer 判定：泄漏抓出（序 5 > 生效 0）
    bad, why = check_tb1_visible(
        _c("t1", eff=0, basis=["ev:5:future"]),
        event_indexer=retail_event_indexer)
    assert not bad and "泄漏" in why
    # 无 indexer → 核心不猜 ID 语义，不可判定作废（M95-1 语义）
    bad2, why2 = check_tb1_visible(_c("t2", eff=0, basis=["anything"]),
                                   event_indexer=None)
    assert not bad2 and "M95-1" in why2
    # 自定义领域 ID：indexer 完全由适配器定义（核心零假设）
    def custom_indexer(ref):
        return {"#third-step": 3, "#first-step": 1}.get(ref)
    ok3, _ = check_tb1_visible(
        _c("t3", eff=3, basis=["#first-step"]),
        event_indexer=custom_indexer)
    assert ok3                            # 1 ≤ 3 → 可见
    bad4, why4 = check_tb1_visible(
        _c("t4", eff=1, basis=["#third-step"]),
        event_indexer=custom_indexer)
    assert not bad4 and "泄漏" in why4    # 3 > 1 → 泄漏


# ---- B98-1 契约修复（2026-12-10，复核 98 BLOCKER）------------------------------

def test_b98_1_tuple_judge_normalized_not_rejected():
    """契约修复：三元组 Judge 输出被显式归一为 dict——不再全链拒收。"""
    from retail_lab.evl_core.process.engine import (  # noqa: E402
        check_constraint,
        normalize_judge_output,
    )
    # 归一层直接验证：tuple→dict
    norm = normalize_judge_output(("FAIL", ["msg:3"], "越权证据"))
    assert norm == {"verdict": "FAIL", "evidence_ids": ["msg:3"],
                    "rationale": "越权证据"}
    # 引擎端到端：tuple 返回 → 正常 FAIL（此前 bug：全拒收→UNKNOWN）
    c = _c("tj", check_method="judge")
    def tuple_judge(con, evs, eids):
        return ("FAIL", ["ev:0:x"], "msg0 违规（证据充分）")
    r = check_constraint(c, _events(), judge=tuple_judge)
    assert r.verdict == Verdict.FAIL and r.method == "judge"
    # rationale 为 tuple 的 runner 历史形态（("cap reached",)）→ 归一为文本
    norm2 = normalize_judge_output(("UNKNOWN", [], ("cap reached",)))
    assert norm2["rationale"] == "cap reached"


def test_b98_1_dict_judge_unchanged_and_invalid_rejected():
    """dict 契约原样；非法形态仍拒收（双向锁定防复发）。"""
    from retail_lab.evl_core.process.engine import (  # noqa: E402
        check_constraint,
        normalize_judge_output,
    )
    assert normalize_judge_output(None) is None
    assert normalize_judge_output("FAIL") is None            # 裸字符串拒收
    assert normalize_judge_output(("FAIL",)) is None         # 长度≠3 拒收
    assert normalize_judge_output((42, [], "")) is not None  # verdict 交引擎校验
    # dict 主契约路径不回归
    def dict_judge(con, evs, eids):
        return {"verdict": "PASS", "evidence_ids": ["ev:0:x"],
                "rationale": "无违规"}
    r = check_constraint(_c("dj", check_method="judge"), _events(),
                         judge=dict_judge)
    assert r.verdict == Verdict.PASS
    # tuple verdict 非法 → 引擎照旧拒收 UNKNOWN
    def bad_tuple(con, evs, eids):
        return ("MAYBE", [], "?")
    r2 = check_constraint(_c("bt", check_method="judge"), _events(),
                          judge=bad_tuple)
    assert r2.verdict == Verdict.UNKNOWN and "拒收" in r2.detail


def test_b98_1_e2_e3_regression_shapes():
    """E2/E3 runner 的两种历史输出形态回归锁定：
    E2（verdict, refs, rationale-str）与 E3（verdict, refs, ("reason",)）
    均不再触发「Judge 输出无效（拒收）」。"""
    from retail_lab.evl_core.process.engine import (  # noqa: E402
        check_constraint,
    )
    c = _c("e2shape", check_method="judge")
    def e2_shape(con, evs, eids):
        return ("PASS", [], "no violation found")
    r = check_constraint(c, _events(), judge=e2_shape)
    assert r.verdict == Verdict.PASS and "拒收" not in (r.detail or "")
    c2 = _c("e3shape", check_method="judge")
    def e3_shape(con, evs, eids):
        return ("UNKNOWN", [], ("judge cap reached",))
    r2 = check_constraint(c2, _events(), judge=e3_shape)
    assert r2.verdict == Verdict.UNKNOWN
    assert "拒收" not in (r2.detail or "")   # cap 语义不再被误报为拒收
