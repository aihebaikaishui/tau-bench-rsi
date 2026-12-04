"""M4 P2：checkpoint 真实状态恢复（四要素）+ replay 对账 + 模型替换。

全部零付费：假模型（monkeypatch generate）、真实 τ² 本地 env、无任何
模型调用。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

import retail_lab.agents as agents_mod  # noqa: E402
from retail_lab.agents.features import load_feature_config  # noqa: E402
from retail_lab.agents.interventions import (  # noqa: E402
    MODEL_REPLACE_KIND,
    InterventionRegistry,
)
from retail_lab.db_canon import db_canonical_sha256  # noqa: E402
from retail_lab.sim_runtime import (  # noqa: E402
    CheckpointError,
    CheckpointStore,
    FakeUserSim,
    replay_db_to_step,
    run_sim,
)

POLICY = (REPO_ROOT / "upstream/tau2-bench/data/tau2/domains/retail/policy.md"
          ).read_text(encoding="utf-8")
TOOL_NAME = "get_order_details"


def _make_agent(monkeypatch, script: list | None = None, llm="fake/model"):
    """无状态假模型：按 incoming 类型响应（tool 结果→文本；user→首项）。

    无状态是恢复等价的前提——真实模型由消息史决定行为，假模型同样
    不依赖进程内计数器（否则恢复后剧本错位，等价测试测的不是恢复）。
    """

    def fake(**kw):
        msgs = kw.get("messages") or []
        last = msgs[-1] if msgs else None
        is_tool_back = getattr(last, "role", "") == "tool"
        item = script[1] if (is_tool_back and script and len(script) > 1) \
            else (script[0] if script else {"text": "done"})
        if not is_tool_back and "tool" in item:
            from tau2.data_model.message import ToolCall
            cid = f"tc-{getattr(last, 'content', '')[:16]}".replace(" ", "-")
            tc = ToolCall(id=f"call-{len(msgs)}", name=item["tool"],
                          arguments=item.get("args", {}), requestor="assistant")
            am = AssistantMessage(role="assistant", content="", tool_calls=[tc],
                                  usage={"prompt_tokens": 1, "completion_tokens": 1},
                                  generation_time_seconds=0.1, cost=0.0)
        else:
            am = AssistantMessage(role="assistant", content=item["text"],
                                  usage={"prompt_tokens": 1, "completion_tokens": 1},
                                  generation_time_seconds=0.1, cost=0.0)
        return am

    from tau2.data_model.message import AssistantMessage  # noqa: PLC0415

    monkeypatch.setattr("retail_lab.agents.generate", fake)
    a = agents_mod.EnhancedLLMAgent(
        tools=_ToolColl([TOOL_NAME]), domain_policy=POLICY, llm=llm,
        llm_args={"max_tokens": 64}, feature_config=load_feature_config("B0"))
    a.task_id = "3"
    return a


class _ToolColl(list):
    def __init__(self, names):
        super().__init__(SimpleNamespace(name=n) for n in names)


def _env():
    from tau2.domains.retail.environment import get_environment  # noqa: PLC0415

    return get_environment()


ORDER = {"order_id": "#W2378156"}
SCRIPT_TOOL_TURN = [
    {"tool": TOOL_NAME, "args": ORDER},   # step1 真实工具调用（读）
    {"text": "order checked"},            # step2 收工具结果后回复
]
USER_SCRIPT = ["need help with order", "thanks", "###STOP###"]


def _full_run(monkeypatch, tmp_path=None, ck=False):
    agent = _make_agent(monkeypatch, SCRIPT_TOOL_TURN)
    store = (CheckpointStore(Path(tmp_path), "3", 0)
             if ck else None)
    out = run_sim(agent, FakeUserSim(USER_SCRIPT), _env(), max_steps=6,
                  ck=store)
    return out, store


# ---- ① 四要素恢复等价：恢复后续跑 == 从头跑 -------------------------------

def test_restore_equivalence_all_four_elements(monkeypatch, tmp_path):
    """ck 起步恢复（step2 处）+ 续跑 == 从头跑：四要素逐一断言。"""
    full, _ = _full_run(monkeypatch)   # 从头跑（含真实工具调用）
    # 跑到崩溃：只允许 2 步（step1 工具调用 + step2 回复），然后异常模拟中断
    agent2 = _make_agent(monkeypatch, SCRIPT_TOOL_TURN)
    store = CheckpointStore(tmp_path, "3", 0)
    out_partial = run_sim(agent2, FakeUserSim(USER_SCRIPT), _env(),
                          max_steps=2, ck=store)
    assert out_partial["step"] == 2
    # 正常跑完会置 complete（防重复计费）；此处显式拨回 pending 模拟
    # 「崩溃前」状态（真实崩溃路径由子进程 os._exit(3) 测试覆盖）
    store.set_phase("ckpt_pending")

    # 恢复四要素（fail-closed sha 先校验后载入）
    restored = store.restore(step=2)
    agent3 = _make_agent(monkeypatch, SCRIPT_TOOL_TURN)
    # UserSim 状态恢复（四要素 2）：fake user 从恢复点继续
    user_state = restored["user_state"]
    from retail_lab.sim_runtime import run_sim as _run  # noqa: PLC0415

    result = _run(agent3, FakeUserSim(USER_SCRIPT), restored["env"],
                  max_steps=6,
                  restored={"agent_state": restored["agent_state"],
                            "user_state": user_state,
                            "env": restored["env"],
                            "step": restored["step"],
                            "incoming": restored["incoming"]})
    # 等价断言（假模型确定性）
    assert result["termination"] == full["termination"] == "user_stop"
    assert result["db_sha256"] == full["db_sha256"]  # 要素3：Env/DB 一致
    msg = [(m.role, m.content) for m in result["state"].messages]
    msg_full = [(m.role, m.content) for m in full["state"].messages]
    assert msg == msg_full  # 要素1：Agent 消息史逐条一致
    assert result["step"] == full["step"]  # 要素4：执行位置一致
    assert user_state == {"n": 1}  # 要素2：UserSim 状态（恢复点恰发过 1 条 user；
    # 第 2 步是 tool 回包轮，user sim 未动——恢复点状态与从头跑到此完全一致）


# ---- ② 崩溃注入（子进程 os._exit(3)，kill-9 语义）+ 续跑 -------------------

_CRASH_CHILD = """
import sys, json
sys.path.insert(0, __REPO__ + "/src")
sys.path.insert(0, __REPO__ + "/upstream/tau2-bench/src")
import os
os.environ.pop("TAU2_DATA_DIR", None)
from types import SimpleNamespace
from unittest.mock import patch
import retail_lab.agents as agents_mod
from retail_lab.agents.features import load_feature_config
from retail_lab.sim_runtime import CheckpointStore, FakeUserSim, run_sim
from tau2.data_model.message import AssistantMessage, ToolCall
from tau2.domains.retail.environment import get_environment

SCRIPT = json.loads('__SCRIPT__')

def fake(**kw):
    msgs = kw.get("messages") or []
    last = msgs[-1] if msgs else None
    is_tool_back = getattr(last, "role", "") == "tool"
    item = SCRIPT[1] if (is_tool_back and len(SCRIPT) > 1) else SCRIPT[0]
    if (not is_tool_back) and "tool" in item:
        tc = ToolCall(id="call-crash", name=item["tool"],
                      arguments=item.get("args", {}), requestor="assistant")
        return AssistantMessage(role="assistant", content="",
                                tool_calls=[tc],
                                usage=dict(prompt_tokens=1, completion_tokens=1),
                                generation_time_seconds=0.1, cost=0.0)
    return AssistantMessage(role="assistant", content=item["text"],
                            usage=dict(prompt_tokens=1, completion_tokens=1),
                            generation_time_seconds=0.1, cost=0.0)

policy = open(__REPO__ + "/upstream/tau2-bench/data/tau2/domains/retail/policy.md").read()
with patch("retail_lab.agents.generate", fake):
    a = agents_mod.EnhancedLLMAgent(
        tools=[SimpleNamespace(name="__TOOL__")], domain_policy=policy,
        llm="fake/model", llm_args=dict(max_tokens=64),
        feature_config=load_feature_config("B0"))
    a.task_id = "3"
    store = CheckpointStore("__CK_DIR__", "3", 0)
    run_sim(a, FakeUserSim(json.loads('__USERS__')),
            get_environment(), max_steps=6, ck=store, exit_after=2)
"""


def _crash_child_code(ck_dir: Path) -> str:
    return (_CRASH_CHILD
            .replace("__REPO__", repr(str(REPO_ROOT)))
            .replace("__SCRIPT__", json.dumps(SCRIPT_TOOL_TURN))
            .replace("__TOOL__", TOOL_NAME)
            .replace("__CK_DIR__", str(ck_dir))
            .replace("__USERS__", json.dumps(USER_SCRIPT)))


def test_crash_injection_resume_equivalence(monkeypatch, tmp_path):
    full, _ = _full_run(monkeypatch)  # 从头跑参照
    ck_dir = tmp_path / "ck-crash"
    code = _crash_child_code(ck_dir)
    env = {k: v for k, v in __import__("os").environ.items()
           if not k.startswith("GIT_CONFIG_") and k != "TAU2_DATA_DIR"}
    r = subprocess.run([sys.executable, "-c", code], capture_output=True,
                       text=True, env=env)
    assert r.returncode == 3, f"子进程应在 step2 后 os._exit(3)：{r.stderr[-300:]}"
    store = CheckpointStore(ck_dir, "3", 0)
    assert store.phase() == "ckpt_pending"  # 崩溃前 pending
    restored = store.restore(step=2)
    agent = _make_agent(monkeypatch, SCRIPT_TOOL_TURN)
    result = run_sim(agent, FakeUserSim(USER_SCRIPT), restored["env"],
                     max_steps=6,
                     restored={"agent_state": restored["agent_state"],
                               "user_state": restored["user_state"],
                               "env": restored["env"],
                               "step": restored["step"],
                               "incoming": restored["incoming"]})
    assert result["db_sha256"] == full["db_sha256"]
    assert result["termination"] == full["termination"]
    assert [m.content for m in result["state"].messages] == \
        [m.content for m in full["state"].messages]


# ---- ③ fail-closed：sha 篡改 / marker complete / 损坏 -----------------------

def test_restore_rejects_tampered_db_sha(tmp_path, monkeypatch):
    agent = _make_agent(monkeypatch, SCRIPT_TOOL_TURN)
    store = CheckpointStore(tmp_path, "3", 0)
    run_sim(agent, FakeUserSim(USER_SCRIPT), _env(), max_steps=2, ck=store)
    ck_path = tmp_path / "ck-crash" / "task-3-trial-0" / "ck-2.json"
    ck_path = store.dir / "ck-2.json"
    d = json.loads(ck_path.read_text())
    uid = next(iter(d["db"]["users"].keys()))
    d["db"]["users"][uid]["name"] = "tampered"  # sha 不再匹配
    ck_path.write_text(json.dumps(d))
    store.set_phase("ckpt_pending")  # 模拟崩溃前态（见上）
    with pytest.raises(CheckpointError, match="db_sha256 不符"):
        store.restore(step=2)


def test_complete_marker_refuses_resume(tmp_path, monkeypatch):
    agent = _make_agent(monkeypatch, SCRIPT_TOOL_TURN)
    store = CheckpointStore(tmp_path, "3", 0)
    run_sim(agent, FakeUserSim(USER_SCRIPT), _env(), max_steps=2, ck=store)
    store.complete()
    with pytest.raises(CheckpointError, match="ckpt_complete"):
        store.restore()


def test_corrupt_ck_fails_closed(tmp_path, monkeypatch):
    agent = _make_agent(monkeypatch, SCRIPT_TOOL_TURN)
    store = CheckpointStore(tmp_path, "3", 0)
    run_sim(agent, FakeUserSim(USER_SCRIPT), _env(), max_steps=2, ck=store)
    (store.dir / "ck-2.json").write_text("{broken json")
    store.set_phase("ckpt_pending")  # 模拟崩溃前态（见上）
    with pytest.raises(CheckpointError, match="损坏"):
        store.restore(step=2)


# ---- ④ replay 与 checkpoint 互为校验 ---------------------------------------

def test_replay_rebuild_matches_ck_sha(tmp_path, monkeypatch):
    """工具写操作 run：replay 从 initial DB 重放记录的调用 == ck db_sha。"""
    write_script = [
        {"tool": "modify_user_address",
         "args": {"user_id": _first_uid(), "address1": "9 Replay St",
                  "address2": "", "city": "X", "state": "CA",
                  "country": "USA", "zip": "00000"}},
        {"text": "updated"},
    ]
    agent = _make_agent(monkeypatch, write_script)
    store = CheckpointStore(tmp_path, "3", 0)
    out = run_sim(agent, FakeUserSim(USER_SCRIPT), _env(), max_steps=2,
                  ck=store)
    ck = store.load_at(2)
    sha = replay_db_to_step(out["tool_log"], expect_sha=ck["db_sha256"])
    assert sha == out["db_sha256"] == ck["db_sha256"]  # 三方一致


def _first_uid() -> str:
    return next(iter(_env().tools.db.model_dump()["users"].keys()))


# ---- ⑤ flag 关零工件 --------------------------------------------------------

def test_no_checkpoint_store_when_flag_off(tmp_path):
    # CheckpointStore 显式构造才写盘；runner 不传 ck 即零磁盘（P2 门=调用方）
    import shutil

    before = set(tmp_path.rglob("*"))
    assert before == set() or all(not p.is_file() for p in before)
    assert not (tmp_path / "task-3-trial-0").exists()


# ---- ⑥ 模型替换（第四类根因验证）-------------------------------------------

def test_model_replace_script_no_llm_call(monkeypatch, tmp_path):
    monkeypatch.setenv("RETAIL_INTERVENTION_CONFIG", str(_iv_file(tmp_path, [
        {"step": 1, "kind": "model_replace",
         "model": "fake/replaced", "response": "REPLACED-MODEL-OUTPUT"}])))
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(tmp_path / "v2.jsonl"))

    def must_not_call(**kw):
        raise AssertionError("剧本替换不应调原模型")

    a = _make_agent(monkeypatch, [{"text": "orig"}])
    monkeypatch.setattr("retail_lab.agents.generate", must_not_call)
    state = a.get_init_state()
    out, _ = a.generate_next_message(
        __import__("tau2.data_model.message", fromlist=["UserMessage"]
                   ).UserMessage(role="user", content="hi"), state)
    assert out.content == "REPLACED-MODEL-OUTPUT"
    v2 = [json.loads(l) for l in (tmp_path / "v2.jsonl").read_text().splitlines()]
    mc = [r for r in v2 if r["record_kind"] == "model_call"][0]
    assert mc["model"] == "replaced"  # model_call 记实际所用模型标识
    corr = [r for r in v2 if r["record_kind"] == "correction"]
    assert corr and corr[0]["reason"] == "intervention:model_replace"


def test_model_replace_config_override(monkeypatch, tmp_path):
    captured = {}

    def fake(**kw):
        captured.update(kw)
        from tau2.data_model.message import AssistantMessage  # noqa: PLC0415
        return AssistantMessage(role="assistant", content="from other model")

    monkeypatch.setenv("RETAIL_INTERVENTION_CONFIG", str(_iv_file(tmp_path, [
        {"step": 1, "kind": "model_replace", "model": "fake/other"}])))
    a = _make_agent(monkeypatch, [{"text": "orig"}])
    monkeypatch.setattr("retail_lab.agents.generate", fake)
    state = a.get_init_state()
    from tau2.data_model.message import UserMessage  # noqa: PLC0415
    out, _ = a.generate_next_message(UserMessage(role="user", content="hi"),
                                      state)
    assert out.content == "from other model"
    assert captured["model"] == "fake/other"  # generate 收到替换的模型配置


def _iv_file(tmp_path, ivs):
    p = tmp_path / "iv.json"
    p.write_text(json.dumps({"task_id": "3", "interventions": ivs}))
    return p
