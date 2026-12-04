#!/usr/bin/env python
"""M4 P2+P3 Evaluator 独立验收（零付费：无状态假模型 + 真实 τ² 本地 env）。

独立场景：task 17 / trial 1、写工具用 return_delivered_order_items（非 Dev 用过的
modify_user_address/get_order_details）。逐项验收 B3（39540ed/65b184f）：
  A. 恢复等价四要素（崩溃后续跑 vs 从头跑：消息史/DB/termination/step/user 位置）
  B. 崩溃注入（子进程 os._exit(3)，marker 停 ckpt_pending）
  C. fail-closed 三态（db_sha 篡改 / complete 拒续跑 / ck 损坏）
  D. 模型替换两例（剧本替换 + 配置替换，含 emitter 记录核对）
  E. fork 四类根因 + 隔离 + paired_keys（§5.2 语义独立复算）
  F. fork 缺锚点 fail-closed
不改任何正式产物。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "upstream" / "tau2-bench" / "src"))

import retail_lab.agents as agents_mod  # noqa: E402
from retail_lab.agents.features import load_feature_config  # noqa: E402
from retail_lab.agents.interventions import InterventionRegistry  # noqa: E402
from retail_lab.db_canon import db_canonical_sha256  # noqa: E402
from retail_lab.sim_runtime import (  # noqa: E402
    CheckpointError, CheckpointStore, FakeUserSim, fork_run, run_sim)
from retail_lab.trace_v2 import _history_sha  # noqa: E402

from tau2.data_model.message import (  # noqa: E402
    AssistantMessage, ToolCall)

POLICY = (REPO / "upstream/tau2-bench/data/tau2/domains/retail/policy.md").read_text()
OUT, RESULTS = [], []


def say(tag, ok, detail=""):
    OUT.append(f"{'PASS' if ok else 'FAIL'}  {tag}: {detail}")
    RESULTS.append((tag, ok))


def note(text):
    OUT.append(f"NOTE  {text}")


def get_env():
    from tau2.domains.retail.environment import get_environment
    return get_environment()


def scenario_args():
    """独立取数：第一个 delivered 订单、其首个 item 与其支付方式。"""
    db = get_env().tools.db.model_dump()
    oid, order = next((k, o) for k, o in db["orders"].items()
                      if o.get("status") == "delivered")
    item = order["items"][0]
    pm = order["payment_history"][0]["payment_method_id"]
    return {"order_id": oid, "item_ids": [item["item_id"]],
            "payment_method_id": pm}


SC = None  # 延迟初始化
GEN = {"calls": [], "n": 0}


def fake_generate(**kw):
    GEN["n"] += 1
    GEN["calls"].append({"model": kw.get("model"),
                         "n_msgs": len(kw.get("messages") or [])})
    msgs = kw.get("messages") or []
    last = msgs[-1] if msgs else None
    n_tc = sum(1 for m in msgs if getattr(m, "role", "") == "tool")
    if getattr(last, "role", "") == "tool" and n_tc == 1:
        # 第一次工具回包 → 写工具
        tc = ToolCall(id="eval-w1", name="return_delivered_order_items",
                      arguments=SC, requestor="assistant")
        return AssistantMessage(role="assistant", content="", tool_calls=[tc],
                                usage={"prompt_tokens": 9, "completion_tokens": 3},
                                generation_time_seconds=0.11, cost=0.0)
    if getattr(last, "role", "") == "tool" and n_tc >= 2:
        # 第二次工具回包 → 文本
        return AssistantMessage(role="assistant",
                                content="eval: return requested", cost=0.0)
    # user → 读工具
    tc = ToolCall(id="eval-r1", name="get_order_details",
                  arguments={"order_id": SC["order_id"]},
                  requestor="assistant")
    return AssistantMessage(role="assistant", content="", tool_calls=[tc],
                            usage={"prompt_tokens": 9, "completion_tokens": 3},
                            generation_time_seconds=0.11, cost=0.0)


class USim(FakeUserSim):
    last_state = None

    def generate_next_message(self, incoming, state):
        msg, ns = super().generate_next_message(incoming, state)
        USim.last_state = ns
        return msg, ns


def make_agent(task_id="17", llm="fake/evalmodel"):
    agents_mod.generate = fake_generate
    return agents_mod.EnhancedLLMAgent(
        tools=[], domain_policy=POLICY, llm=llm,
        llm_args={"max_tokens": 64}, feature_config=load_feature_config("B0"),
        task=SimpleNamespace(id=task_id))


def hist(state):
    return [(getattr(m, "role", None), getattr(m, "content", None))
            for m in state.messages]


def write_iv_cfg(tmp, ivs, task="17"):
    p = tmp / "iv.json"
    p.write_text(json.dumps({"task_id": task, "interventions": ivs},
                            ensure_ascii=False))
    import os
    os.environ["RETAIL_INTERVENTION_CONFIG"] = str(p)
    return p


CHILD = r'''
import sys, os
sys.path.insert(0, {repo!r}/src)
sys.path.insert(0, {repo!r}/upstream/tau2-bench/src)
sys.path.insert(0, {repo!r})
import retail_lab.agents as agents_mod
from retail_lab.agents.features import load_feature_config
from retail_lab.sim_runtime import CheckpointStore, run_sim
from retail_lab.db_canon import db_canonical_sha256
from tests_fixtures import make_child_agent, USim as _US  # noqa
'''


def main():
    import os
    global SC
    tmp = Path("/tmp/p2p3-eval"); shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    os.environ.pop("RETAIL_INTERVENTION_CONFIG", None)
    os.environ.pop("RETAIL_TRACE_V2_OUT", None)
    SC = scenario_args()
    note(f"scenario: order={SC['order_id']} item={SC['item_ids'][0]} "
         f"pm={SC['payment_method_id']}")

    USER = ["eval-u0", "eval-u1"]

    # ---- 主线全跑（ck 记录用于 fork） ----
    ck_main = CheckpointStore(tmp / "ck-main", "17", 1)
    main_agent = make_agent()
    usim = USim(USER)
    main_res = run_sim(main_agent, usim, get_env(), max_steps=8, ck=ck_main)
    note(f"mainline: termination={main_res['termination']} "
         f"step={main_res['step']} tool_log={main_res['tool_log']} "
         f"db_sha={main_res['db_sha256'][:12]}…")

    # ---- A+B: 崩溃续跑等价（子进程 os._exit(3)） ----
    R, U = str(REPO), str(tmp / "ck-crash")
    child = tmp / "child.py"
    child.write_text(f"""
import sys
from types import SimpleNamespace
sys.path.insert(0, {R!r} + '/src')
sys.path.insert(0, {R!r} + '/upstream/tau2-bench/src')
import retail_lab.agents as agents_mod
from retail_lab.agents.features import load_feature_config
from retail_lab.sim_runtime import CheckpointStore, FakeUserSim, run_sim
from tau2.data_model.message import AssistantMessage, ToolCall
POLICY = open({R!r} + '/upstream/tau2-bench/data/tau2/domains/retail/policy.md').read()
SC = {SC!r}
def fake_generate(**kw):
    msgs = kw.get("messages") or []
    last = msgs[-1] if msgs else None
    n_tc = sum(1 for m in msgs if getattr(m, "role", "") == "tool")
    if getattr(last, "role", "") == "tool" and n_tc == 1:
        tc = ToolCall(id="eval-w1", name="return_delivered_order_items", arguments=SC, requestor="assistant")
        return AssistantMessage(role="assistant", content="", tool_calls=[tc], usage={{"prompt_tokens": 9, "completion_tokens": 3}}, generation_time_seconds=0.11, cost=0.0)
    if getattr(last, "role", "") == "tool" and n_tc >= 2:
        return AssistantMessage(role="assistant", content="eval: return requested", cost=0.0)
    tc = ToolCall(id="eval-r1", name="get_order_details", arguments={{"order_id": SC["order_id"]}}, requestor="assistant")
    return AssistantMessage(role="assistant", content="", tool_calls=[tc], usage={{"prompt_tokens": 9, "completion_tokens": 3}}, generation_time_seconds=0.11, cost=0.0)
agents_mod.generate = fake_generate
from tau2.domains.retail.environment import get_environment
agent = agents_mod.EnhancedLLMAgent(tools=[], domain_policy=POLICY, llm="fake/evalmodel", llm_args={{"max_tokens": 64}}, feature_config=load_feature_config("B0"), task=SimpleNamespace(id="17"))
store = CheckpointStore({U!r}, "17", 1)
run_sim(agent, FakeUserSim({USER!r}), get_environment(), max_steps=8, ck=store, exit_after=2)
""")
    p = subprocess.run([sys.executable, str(child)], capture_output=True,
                      text=True)
    say("B1 崩溃子进程 rc==3", p.returncode == 3,
        f"rc={p.returncode}（stderr 尾：{p.stderr.strip()[-80:]!r}）")
    ck_crash = CheckpointStore(tmp / "ck-crash", "17", 1)
    say("B2 marker 停在 ckpt_pending", ck_crash.phase() == "ckpt_pending",
        f"phase={ck_crash.phase()}")
    say("B3 ck-2 已落盘", (ck_crash.dir / "ck-2.json").exists(),
        f"files={sorted(p.name for p in ck_crash.dir.glob('ck-*.json'))}")

    restored = ck_crash.restore(2)
    cont = run_sim(make_agent(), USim(USER), restored["env"], max_steps=8,
                   restored={**restored, "tool_log": []})
    say("A1 消息史四要素·agent（逐条等价）",
        hist(cont["state"]) == hist(main_res["state"]),
        f"n={len(hist(cont['state']))} vs {len(hist(main_res['state']))}")
    say("A2 env（db_sha256 等价）",
        cont["db_sha256"] == main_res["db_sha256"],
        f"{cont['db_sha256'][:12]}… vs {main_res['db_sha256'][:12]}…")
    say("A3 termination 等价", cont["termination"] == main_res["termination"],
        f"{cont['termination']} vs {main_res['termination']}")
    say("A4 执行位置（step）等价", cont["step"] == main_res["step"],
        f"{cont['step']} vs {main_res['step']}")
    say("A5 user_state 位置等价", USim.last_state == {"n": 3},
        f"last_state={USim.last_state}（u0,u1,stop=3）")

    # ---- C: fail-closed 三态 ----
    tam = tmp / "ck-tamper"; shutil.copytree(tmp / "ck-crash", tam)
    ckf = tam / "task-17-trial-1" / "ck-2.json"
    d = json.loads(ckf.read_text()); d["db_sha256"] = "0" * 64
    ckf.write_text(json.dumps(d))
    try:
        CheckpointStore(tam, "17", 1).restore(2)
        say("C1 db_sha 篡改拒载", False, "未抛错")
    except CheckpointError as e:
        say("C1 db_sha 篡改拒载", "不符" in str(e), f"{e}")
    comp = CheckpointStore(tmp / "ck-main", "17", 1)  # complete 后的主线
    try:
        comp.restore(2)
        say("C2 ckpt_complete 拒续跑", False, "未抛错")
    except CheckpointError as e:
        say("C2 ckpt_complete 拒续跑", "拒绝续跑" in str(e), f"{e}")
    cor = tmp / "ck-corrupt"; shutil.copytree(tmp / "ck-crash", cor)
    (cor / "task-17-trial-1" / "ck-2.json").write_text("{ not json")
    try:
        CheckpointStore(cor, "17", 1).restore(2)
        say("C3 ck 损坏拒载 fail-closed", False, "未抛错")
    except CheckpointError as e:
        say("C3 ck 损坏拒载 fail-closed", "损坏" in str(e), f"{e}")

    # ---- D: 模型替换两例 ----
    os.environ["RETAIL_TRACE_V2_OUT"] = str(tmp / "mr.jsonl")
    os.environ["RETAIL_TRACE_V2_RUN_ID"] = "p23-eval"
    os.environ["RETAIL_TRACE_V2_TRIAL"] = "1"
    write_iv_cfg(tmp, [{"step": 2, "kind": "model_replace",
                        "response": "EVAL-MR-SCRIPT-9"}])
    GEN["n"] = 0
    mr_agent = make_agent()
    mr_res = run_sim(mr_agent, USim(USER), get_env(), max_steps=8)
    a2 = [c for r, c in hist(mr_res["state"]) if r == "assistant"][1]
    say("D1 剧本替换：step2 返回预置、模型恰少调一次",
        a2 == "EVAL-MR-SCRIPT-9" and GEN["n"] == mr_res["step"] - 1,
        f"assistant[1]={a2!r} generate_calls={GEN['n']} steps={mr_res['step']}")
    recs = [json.loads(l) for l in (tmp / "mr.jsonl").read_text().splitlines()]
    corr = [r for r in recs if r["record_kind"] == "correction"]
    mcs = [r for r in recs if r["record_kind"] == "model_call"]
    say("D2 correction 记 intervention_kind=model_replace 且 after_sha 非空",
        any(c.get("intervention_kind") == "model_replace"
            and c.get("reason") == "intervention:model_replace"
            and c.get("after_sha256") for c in corr),
        f"n_corr={len(corr)}")
    corr_after = next((c.get("after_sha256") for c in corr
                       if c.get("intervention_kind") == "model_replace"), "")
    say("D3 model_call 记剧本源标识 scripted://<sha16>（M78-M2 新口径，"
        "sha16 与 correction after_sha 一致）",
        any(m.get("model", "").lstrip("/") == corr_after[:16]
            and m.get("provider") == "scripted:" for m in mcs),
        f"models={[(m.get('model'), m.get('provider')) for m in mcs]} "
        f"corr_after_sha16={corr_after[:16]}")
    write_iv_cfg(tmp, [{"step": 2, "kind": "model_replace",
                        "model": "fake/eval-swapped"}])
    GEN["calls"] = []
    GEN["calls"] = []
    d4 = run_sim(make_agent(), USim(USER), get_env(), max_steps=8)
    others = [c["model"] for c in GEN["calls"] if c is not GEN["calls"][1]]
    say("D4 配置替换：generate 实际收到换的 model（仅 step2）",
        GEN["calls"][1]["model"] == "fake/eval-swapped"
        and len(GEN["calls"]) == d4["step"]
        and set(others) == {"fake/evalmodel"},
        f"models={[c['model'] for c in GEN['calls']]} steps={d4['step']}")
    os.environ.pop("RETAIL_TRACE_V2_OUT", None)

    # ---- E: fork 四类 + 隔离 + paired_keys（主线已 ckpt_complete，直接 fork） ----
    store = CheckpointStore(tmp / "ck-main", "17", 1)
    say("E0 主线 marker=ckpt_complete（fork-from-complete 前提）",
        store.phase() == "ckpt_complete", f"phase={store.phase()}")
    ck_files_before = sorted(p.name for p in store.dir.glob("ck-*.json"))
    marker_before = store.phase()
    ck2 = store.load_at(2)

    def agent_factory():
        return make_agent()

    base_fork = fork_run(tmp / "ck-main", "17", 1, at_step=2,
                         agent_factory=agent_factory, user_sim=USim(USER),
                         max_steps=8)
    say("E1 隔离：fork 不追加/改写主线 ck、marker 仍 complete",
        sorted(p.name for p in store.dir.glob("ck-*.json")) == ck_files_before
        and store.phase() == marker_before == "ckpt_complete",
        f"phase={store.phase()}（fork 后零写回）")
    say("E1b fork-from-complete 产物含 fork_readonly/fork_run_id",
        base_fork.get("fork_readonly") is True
        and base_fork.get("fork_run_id") == "fork-17-1-at2",
        f"fork_run_id={base_fork.get('fork_run_id')}")
    say("E2 paired_keys：input_sha256==锚点 history_sha256",
        base_fork["fork_input_sha256"] == ck2["history_sha256"],
        f"{base_fork['fork_input_sha256'][:12]}…")
    indep = _history_sha(
        [{"role": m.get("role"), "content": m.get("content")}
         for m in ck2["messages"]], len(ck2["messages"]))
    say("E3 §5.2 语义独立复算（_history_sha 同源）",
        indep == ck2["history_sha256"], f"{indep[:12]}…")
    say("E4 无干预 fork == 主线全等（db_sha/termination/消息史）",
        base_fork["db_sha256"] == main_res["db_sha256"]
        and base_fork["termination"] == main_res["termination"]
        and hist(base_fork["state"]) == hist(main_res["state"]),
        "根因②前缀重放全等")

    reg_o = InterventionRegistry({"task_id": "17", "interventions": [
        {"step": 3, "kind": "context_inject", "text": "EVAL-ORACLE-777"}]})
    oracle = fork_run(tmp / "ck-main", "17", 1, at_step=2,
                      agent_factory=agent_factory, user_sim=USim(USER),
                      max_steps=8, registry=reg_o)
    anchor_msgs = [m["content"] for m in ck2["messages"]]
    say("E5 根因① Oracle 注入进轨迹（锚点前缀=主线前缀）",
        any("EVAL-ORACLE-777" in (c or "")
            for _, c in hist(oracle["state"]))
        and [c for _, c in hist(main_res["state"])][:len(anchor_msgs)]
        == anchor_msgs, "注入在、前缀一致")

    reg_t = InterventionRegistry({"task_id": "17", "interventions": [
        {"step": 3, "kind": "tool_result_replace", "call_id": "eval-r1",
         "content": "EVAL-FAKE-READ-RESULT"}]})
    trep = fork_run(tmp / "ck-main", "17", 1, at_step=2,
                    agent_factory=agent_factory, user_sim=USim(USER),
                    max_steps=8, registry=reg_t)
    replaced_seen = any("EVAL-FAKE-READ-RESULT" in (c or "")
                        for _, c in hist(trep["state"]))
    mainline_has = any("EVAL-FAKE-READ-RESULT" in (c or "")
                       for _, c in hist(main_res["state"]))
    say("E6 根因③ 工具结果替换在 fork 生效（非平凡）",
        replaced_seen and not mainline_has
        and len(trep.get("fork_tool_replace_records") or []) == 1
        and trep["db_sha256"] == main_res["db_sha256"],
        f"替换进轨迹={replaced_seen}、主线无={not mainline_has}、"
        f"替换记录 n={len(trep.get('fork_tool_replace_records') or [])}、"
        f"db_sha 与主线相等={trep['db_sha256'] == main_res['db_sha256']}")

    reg_m = InterventionRegistry({"task_id": "17", "interventions": [
        {"step": 3, "kind": "model_replace",
         "response": "EVAL-FORK-MR-9"}]})
    mrep = fork_run(tmp / "ck-main", "17", 1, at_step=2,
                    agent_factory=agent_factory, user_sim=USim(USER),
                    max_steps=8, registry=reg_m)
    say("E7 根因④ 模型替换进轨迹且主线无",
        any(c == "EVAL-FORK-MR-9" for _, c in hist(mrep["state"]))
        and not any(c == "EVAL-FORK-MR-9" for _, c in hist(main_res["state"])),
        "fork 有、主线无")

    # ---- F: 缺锚点 fail-closed ----
    try:
        fork_run(tmp / "ck-main", "17", 1, at_step=99,
                 agent_factory=agent_factory, user_sim=USim(USER),
                 max_steps=8)
        say("F1 fork 缺锚点 fail-closed", False, "未抛错")
    except CheckpointError as e:
        say("F1 fork 缺锚点 fail-closed", "不存在" in str(e), f"{e}")

    print("\n".join(OUT))
    n_fail = sum(1 for _, ok in RESULTS if not ok)
    print(f"\n== {len(RESULTS)} checks, {n_fail} FAIL ==")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
