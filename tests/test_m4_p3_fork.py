"""M4 P3：fork/配对对照——四类根因验证各跑通一次（零付费假模型）。

四类（计划 V2.1:218/397）：Oracle Context=上下文注入、前缀重放=replay
对账、工具结果替换、模型替换。配对键 §5.2：input_sha256=_history_sha 语义
于分叉锚点。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

import retail_lab.agents as agents_mod  # noqa: E402
from retail_lab.agents.features import load_feature_config  # noqa: E402
from retail_lab.agents.interventions import InterventionRegistry  # noqa: E402
from retail_lab.sim_runtime import (  # noqa: E402
    CheckpointStore,
    FakeUserSim,
    fork_run,
    run_sim,
)

from tests.test_m4_p2_checkpoint import (  # noqa: E402
    ORDER,
    POLICY,
    SCRIPT_TOOL_TURN,
    TOOL_NAME,
    _env,
    _make_agent,
    _ToolColl,
    USER_SCRIPT,
)


def _baseline(monkeypatch, tmp_path, name="ck-base"):
    """主线：跑到 ck（每步落盘），产出主线终局 + ck store。"""
    # M78-A1 修复后：主线跑完置 ckpt_complete，fork 走只读通道直接分叉
    # （不再拨回 pending——那是破坏防重复计费的绕过手法，已删）
    agent = _make_agent(monkeypatch, SCRIPT_TOOL_TURN)
    store = CheckpointStore(tmp_path / name, "3", 0)
    out = run_sim(agent, FakeUserSim(USER_SCRIPT), _env(), max_steps=6,
                  ck=store)
    assert store.phase() == "ckpt_complete"  # 正常完成主线
    return out, store


def _agent_factory():
    def factory():
        a = agents_mod.EnhancedLLMAgent(
            tools=_ToolColl([TOOL_NAME]), domain_policy=POLICY,
            llm="fake/model", llm_args={"max_tokens": 64},
            feature_config=load_feature_config("B0"))
        a.task_id = "3"
        return a
    return factory


# ---- fork 隔离与配对键 ------------------------------------------------------

def test_fork_isolation_and_paired_key(monkeypatch, tmp_path):
    """fork 不写主线 ck、主线对象零污染；分叉点配对键两侧一致。"""
    baseline, store = _baseline(monkeypatch, tmp_path)
    ck_files_before = sorted(p.name for p in store.dir.glob("ck-*.json"))
    marker_before = store.phase()

    cand = fork_run(store.dir.parent, "3", 0, at_step=2,
                    agent_factory=_agent_factory(),
                    user_sim=FakeUserSim(USER_SCRIPT), max_steps=6)

    # 隔离断言：主线 ck 目录未被 fork 追加/改写，marker 仍 complete
    assert sorted(p.name for p in store.dir.glob("ck-*.json")) == ck_files_before
    assert store.phase() == marker_before == "ckpt_complete"
    # 只读通道标记（M78-A1）
    assert cand["fork_readonly"] is True and cand["fork_run_id"]
    # 配对键（§5.2）：分叉点 input_sha256 = 锚点消息前缀 sha
    ck2 = store.load_at(2)
    assert cand["fork_input_sha256"] == ck2["history_sha256"]
    assert cand["fork_input_sha256"] == cand["fork_history_sha256"]
    # baseline 同一锚点重放重建（前缀重放原语）sha 对账一致
    baseline_sha = ck2["history_sha256"]
    cand_sha = cand["fork_history_sha256"]
    assert baseline_sha == cand_sha  # 前缀重放与 ck 互为校验


# ---- 四类根因验证机制各一次 -------------------------------------------------

def _fork_with(monkeypatch, tmp_path, ivs, name):
    baseline, store = _baseline(monkeypatch, tmp_path, name=name)
    reg = InterventionRegistry({"task_id": "3", "interventions": ivs})
    cand = fork_run(store.dir.parent, "3", 0, at_step=2,
                    agent_factory=_agent_factory(),
                    user_sim=FakeUserSim(USER_SCRIPT), max_steps=6,
                    registry=reg)
    return baseline, cand


def test_rootcause_1_oracle_context_inject(monkeypatch, tmp_path):
    """类 1 Oracle Context：分叉点注入参考信息，后续轨迹分叉。"""
    baseline, store = _baseline(monkeypatch, tmp_path, name="ck-oracle")
    reg = InterventionRegistry({"task_id": "3", "interventions": [
        {"step": 3, "kind": "context_inject",
         "text": "ORACLE: order is eligible"}]})
    cand = fork_run(store.dir.parent, "3", 0, at_step=2,
                    agent_factory=_agent_factory(),
                    user_sim=FakeUserSim(USER_SCRIPT), max_steps=6,
                    registry=reg)
    base_msgs = [m.content for m in baseline["state"].messages]
    cand_msgs = [m.content for m in cand["state"].messages]
    # 分叉点（step2）之前逐条一致（前缀等价）
    anchor_msgs = [m["content"] for m in store.load_at(2)["messages"]]
    assert base_msgs[: len(anchor_msgs)] == anchor_msgs
    # 注入产生了新增 system 消息（分叉效果）
    assert any("ORACLE: order is eligible" in (c or "")
               for c in cand_msgs if c)


def test_rootcause_2_prefix_replay_rebuild(monkeypatch, tmp_path):
    """类 2 前缀重放：从 ck 重建到锚点，状态与主线一致（不改任何干预）。"""
    baseline, cand = _fork_with(monkeypatch, tmp_path, [], "ck-replay")
    # 无干预 fork == 主线续跑：终局与主线全等
    assert cand["db_sha256"] == baseline["db_sha256"]
    assert cand["termination"] == baseline["termination"]
    assert [m.content for m in cand["state"].messages] == \
        [m.content for m in baseline["state"].messages]


def test_rootcause_3_tool_result_replace(monkeypatch, tmp_path):
    """类 3 工具结果替换（FINDING-1 修复后）：替换内容进入 fork 轨迹。"""
    # 剧本让 step3（fork 后首轮）真实调读工具，call_id 由消息数决定
    baseline, store = _baseline(monkeypatch, tmp_path, name="ck-tool")
    reg = InterventionRegistry({"task_id": "3", "interventions": [
        {"step": 3, "kind": "tool_result_replace", "call_id": "*",
         "once": True,  # 门禁③：通配须显式一次性消费
         "content": "FAKE-RESULT: refund already issued"}]})
    cand = fork_run(store.dir.parent, "3", 0, at_step=2,
                    agent_factory=_agent_factory(),
                    user_sim=FakeUserSim(USER_SCRIPT), max_steps=6,
                    registry=reg)
    # 替换内容出现在 fork 轨迹（不再是平凡通过）
    cand_msgs = [m.content for m in cand["state"].messages]
    assert any("FAKE-RESULT: refund already issued" in (c or "")
               for c in cand_msgs)
    # 替换记录在案；DB 不动
    assert cand["fork_tool_replace_records"], "替换必须实际发生"
    assert cand["db_sha256"] == baseline["db_sha256"]
    # 主线轨迹无替换内容（隔离）
    base_msgs = [m.content for m in baseline["state"].messages]
    assert not any("FAKE-RESULT" in (c or "") for c in base_msgs)


def test_rootcause_4_model_replace(monkeypatch, tmp_path):
    """类 4 模型替换：分叉点后换剧本模型输出。"""
    baseline, cand = _fork_with(monkeypatch, tmp_path, [
        {"step": 3, "kind": "model_replace", "model": "fake/replaced",
         "response": "REPLACED-FORK-OUTPUT"}],
        "ck-model")
    cand_msgs = [m.content for m in cand["state"].messages]
    assert "REPLACED-FORK-OUTPUT" in cand_msgs  # 替换输出进入轨迹
    base_msgs = [m.content for m in baseline["state"].messages]
    assert "REPLACED-FORK-OUTPUT" not in base_msgs


# ---- fork 不存在的锚点 fail-closed ------------------------------------------

def test_fork_missing_anchor_fails_closed(monkeypatch, tmp_path):
    _, store = _baseline(monkeypatch, tmp_path)
    with pytest.raises(Exception, match="不存在"):
        fork_run(store.dir.parent, "3", 0, at_step=99,
                 agent_factory=_agent_factory(),
                 user_sim=FakeUserSim(USER_SCRIPT), max_steps=6)


# ---- paired_keys 冻结清单（M3.1 协议 B4 版） ---------------------------------

def test_paired_keys_freeze_protocol(monkeypatch, tmp_path):
    """配对键冻结：baseline 锚点键与 candidate 逐格比对，任一不匹配即中止。"""
    baseline, store = _baseline(monkeypatch, tmp_path, name="ck-keys")
    keys = [{"task_id": "3", "trial": 0,
             "input_sha256": store.load_at(2)["history_sha256"],
             "model_config_sha": "cfg-sha-for-test"}]
    # candidate 分叉
    cand = fork_run(store.dir.parent, "3", 0, at_step=2,
                    agent_factory=_agent_factory(),
                    user_sim=FakeUserSim(USER_SCRIPT), max_steps=6)
    matched = all(cand["fork_input_sha256"] == k["input_sha256"]
                  for k in keys)
    assert matched  # 逐格比对全等才继续（不匹配即中止的机制在 fork_run 锚点读取）
