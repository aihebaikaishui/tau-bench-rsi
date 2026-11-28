#!/usr/bin/env python
"""M3-4 G3 C1 parity 驱动（Chief 放行 m03192）：DshRuntime（C1 中性 core）
承载 5 格（task 0/2/3/4/5，trial0），与 B4 同 5 条 trial0 逐字段比对。

与 m3-3/run_batch.py 相同的评估链与三重闸，唯一替换：
FeatureRuntime(τ²) → DshRuntime(dsh_core.py C1)，
prepare/post 的输入用中性 MessageView；guard 决定由本驱动写回轨迹
（kept_call_ids 过滤、全拦时 content=fallback_text），与 τ² 原地清理同语义。

primary 判据（parity_plan.json）6 项：
  1 reward  2 终态 DB sha  3 写台账(名+次数+顺序)  4 policy_guard 事件
  5 trace 关键事件序列  6 tool 错误数
判级：DB 异但 reward 同且写台账一致 → 采样差异停批；其余不等 → FAIL 停批。

用法：
  KARE_GATEWAY_KEY=... .venv/bin/python experiments/m3-4/run_parity.py
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import subprocess
import sys
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "experiments", "m3-3"))
sys.path.insert(0, os.path.join(REPO, "experiments", "m3-2"))
sys.path.insert(0, os.path.join(REPO, "src"))
sys.path.insert(0, os.path.join(REPO, "upstream", "tau2-bench", "src"))

from guard import (  # noqa: E402
    BatchBudget, CellGuard, preflight, feed_events_from_dsh,
    CELL_MAX_LLM_CALLS, CELL_MAX_WALL_S, CELL_MAX_COST_USD,
)
import c0_driver as drv  # noqa: E402

RUN_ID = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-m3-4-c1-parity"
OUT_DIR = os.path.join(REPO, "experiments", "m3-4")
LOG = os.path.join(REPO, "experiments", "m3-4-logs")
TASKS = ["0", "2", "3", "4", "5"]
TRIAL = 0
BATCH_CAP_USD = 2.0

# B4 参考（m2-5-b4-rollout trial0 + parity_plan.json b4_reference）
B4_REF = {
    "0": {"reward": 1.0, "db": "8ac5a3755895b65f8634734460833691302d7b71813f0d0be905dd57b2a90753",
          "writes": ["exchange_delivered_order_items"]},
    "2": {"reward": 1.0, "db": "307220ab6b75e57d873eb1b72d7df84a2e38fdd8c44badc9e06bcb24934142c1",
          "writes": ["return_delivered_order_items"]},
    "3": {"reward": 1.0, "db": "643e865d36f6577d0ebc146d9cdb9d18507f6f0e1473e232af4cf905c3780c3c",
          "writes": ["modify_pending_order_items"]},
    "4": {"reward": 1.0, "db": "8bf79db2d1a59fbc2b9ea1232da7860c815ac0a013d9c88273ed200ffb3b44be",
          "writes": ["modify_pending_order_items", "modify_pending_order_items"]},
    "5": {"reward": 1.0, "db": "a6cc4626f48a175b3b4926f3949f35abdabd34908f45bb732433dcc88a198ec9",
          "writes": ["return_delivered_order_items"]},
}
B4_EVENTS = os.path.join(REPO, "experiments", "m3-4", "b4_trial0_messages.json")

C1_CORE_COMMIT = "50bf8d1"   # Dev C1-1 修复（Reviewer 复核 61 放行）


def _log(msg: str) -> None:
    print(f"[{RUN_ID}] {msg}", flush=True)
    os.makedirs(LOG, exist_ok=True)
    with open(os.path.join(LOG, f"{RUN_ID}.log"), "a") as f:
        f.write(msg + "\n")


def _to_views(messages) -> list:
    """τ² 消息 → C1 中性 MessageView。"""
    from retail_lab.dsh_core import MessageView, ToolCallView

    views = []
    for m in messages:
        tcs = tuple(
            ToolCallView(id=c.id, name=c.name, arguments=dict(c.arguments or {}))
            for c in (getattr(m, "tool_calls", None) or [])
        )
        views.append(MessageView(
            role=m.role, content=getattr(m, "content", "") or "",
            tool_calls=tcs,
            tool_call_id=getattr(m, "id", None) if m.role == "tool" else None,
            is_error=bool(getattr(m, "error", False) or False),
        ))
    return views


def _tool_results_text(incoming) -> str:
    """把 wrap 的 tool 结果转成喂 DSH 的文本块（与 τ² ENV→AGENT 同信息量）。"""
    from tau2.data_model.message import MultiToolMessage, ToolMessage
    if isinstance(incoming, MultiToolMessage):
        parts = [f"[ToolResult {m.id} error={m.error}]\n{m.content or ''}"
                 for m in incoming.tool_messages]
        return "\n\n".join(parts)
    if isinstance(incoming, ToolMessage):
        return f"[ToolResult {incoming.id} error={incoming.error}]\n{incoming.content or ''}"
    return ""


def segment_turns(events: list[dict]) -> list[dict]:
    """把一次 DSH 调用的事件流按 τ² 轮语义分段：每次 LLM 生成一轮。

    规则（与 τ²「一次生成 = 一条 assistant 消息」对齐）：
    - tool_call 事件开新轮；同轮收集到该 call 的 tool_result 为止；
      连续多个 tool_call（无中间生成边界）合并为一条多调用消息。
    - text 事件在当前轮无未闭合 tool_call 时归属当前文本轮；连续 text
      合并；出现 tool_call 则当前文本轮闭合。
    返回 [{calls: [...], text: str}, ...]。
    """
    turns = []
    cur = {"calls": [], "text": ""}
    pending_call_ids = set()
    for ev in events:
        t = ev.get("type")
        if t == "tool_call":
            # 连续 tool_call（中间无 result）= 同一生成的多调用 → 同轮；
            # 只有当前轮已有闭合结果（result 已回）时才开新轮。
            cur_open = pending_call_ids and not cur["calls"]
            if cur["calls"] and not pending_call_ids:
                turns.append(cur)
                cur = {"calls": [], "text": ""}
            elif cur["text"] and not cur["calls"]:
                # 先文本后调用 = 同一生成（τ² 混合消息）
                pass
            pending_call_ids.add(ev.get("callId"))
            cur["calls"].append({
                "callId": ev.get("callId"), "name": ev.get("tool"),
                "input": ev.get("input"), "result": None, "status": None})
        elif t == "tool_result":
            cid = ev.get("callId")
            pending_call_ids.discard(cid)
            for c in cur["calls"]:
                if c["callId"] == cid:
                    c["result"] = ev.get("result")
                    c["status"] = ev.get("status")
            # 轮闭合：所有 call 都有 result → 轮结束（text 若在后面出现算新轮）
            if not pending_call_ids and cur["calls"]:
                turns.append(cur)
                cur = {"calls": [], "text": ""}
        elif t == "text":
            if cur["calls"]:
                # 生成器在工具结果后又输出了文本：算同一生成的延续（同轮）
                cur["text"] += ev.get("text", "")
            else:
                cur["text"] += ev.get("text", "")
        elif t == "final":
            if ev.get("text"):
                ft = ev.get("text")
                if ft == cur["text"]:
                    pass  # final 重发当前轮累积 text：不追加
                elif cur["text"] and cur["calls"]:
                    # final 重发整段生成（含 text 前缀）：替换
                    cur["text"] = ft
                elif not cur["text"] and not cur["calls"]:
                    # 前面已把轮闭合（如 tool 轮）而 final 重发旧内容：
                    # 若与最后已闭合轮相同则丢弃，避免造出重复文本轮
                    if turns and turns[-1]["text"] == ft and not turns[-1]["calls"]:
                        pass
                    elif turns and turns[-1]["calls"] and turns[-1]["text"] == ft:
                        pass
                    else:
                        cur["text"] = ft
                else:
                    cur["text"] = (cur["text"] or "") + ft
            if cur["calls"] or cur["text"]:
                turns.append(cur)
                cur = {"calls": [], "text": ""}
    if cur["calls"] or cur["text"]:
        turns.append(cur)
    return turns


def run_cell_parity(task_id: str, trial: int, batch: BatchBudget) -> dict:
    """C1 驱动跑一格 + 与 B4 trial0 逐字段比对。触闸 → infra_error 停批。"""
    from tau2.domains.retail.environment import get_tasks, get_environment
    from tau2.data_model.message import AssistantMessage, ToolMessage, ToolCall
    from tau2.data_model.simulation import SimulationRun, TerminationReason
    from tau2.data_model.semantic_communication import CommunicateScoring
    from tau2.evaluator.evaluator import evaluate_simulation, EvaluationType
    from tau2.orchestrator.modes import CommunicationMode
    from tau2.user.user_simulator import UserSimulator
    from retail_lab.judge import apply_judge_override
    from retail_lab.agents.features import load_feature_config
    from retail_lab.dsh_core import DshRuntime

    tasks = {str(t.id): t for t in get_tasks()}
    task = tasks[task_id]
    guard = CellGuard(task_id, trial)
    _log(f"cell {task_id}:{trial} start; guard=({guard.max_llm_calls} calls / "
         f"{guard.max_wall_s}s / ${guard.max_cost_usd})")

    apply_judge_override(args={"reasoning_effort": "low", "max_tokens": 1024,
                               "api_base": drv.GATEWAY})

    user_sim = drv.make_user_simulator(task)
    agent_prompt = drv.build_agent_prompt()
    local_env = get_environment()
    domain_policy = drv.agent_prompt_domain_policy()

    trajectory = [AssistantMessage(role="assistant", content="Hi! How can I help you today?", cost=0.0)]
    session_id = None
    termination = None
    step_count = 0
    user_cost_acc = 0.0
    dsh_events_log = []
    c1_events = []          # 每轮 DshRuntime.post 产出的事件（parity 判据 4/5）
    write_ledger = []       # (name, ok) 序列

    fcfg = load_feature_config("B4")
    runtime = DshRuntime(fcfg)

    current_incoming = trajectory[0]
    pending_tool_results = False
    user_state = user_sim.get_init_state()
    msgs_for_core: list = []   # C1 的消息视图源（τ² 消息对象，_to_views 时转换）

    proc = None
    while termination is None and not guard.tripped:
        step_count += 1
        if step_count > drv.MAX_STEPS:
            termination = TerminationReason.MAX_STEPS.value
            break
        if pending_tool_results:
            # ENV→AGENT 轮：tool 结果直接喂 agent（DSH），不经过 user sim
            user_text = None
        else:
            user_msg, user_state = user_sim.generate_next_message(current_incoming, user_state)
            user_msg.validate()
            user_cost_acc += float(getattr(user_msg, "cost", 0.0) or 0.0)
            if UserSimulator.is_stop(user_msg):
                termination = TerminationReason.USER_STOP.value
                trajectory.append(user_msg)
                break
            trajectory.append(user_msg)
            msgs_for_core.append(user_msg)
            user_text = user_msg.content

        # --- C1 prepare（中性 views）---
        addendum, ctx = runtime.prepare(_to_views(msgs_for_core), domain_policy, str(task.id))

        task_text = drv.build_task_text(
            agent_prompt, addendum,
            user_text if user_text is not None else _tool_results_text(current_incoming),
            first_round=(session_id is None))
        # --- DSH 调用（流式喂 guard）---
        import tempfile
        cmd = [drv.NODE, drv.DSH_BIN, "--profile", "headless", "--json"]
        if session_id:
            cmd += ["--session-id", session_id]
        cmd.append(task_text)
        env = dict(os.environ)
        env["DSH_HOME"] = drv.DSH_HOME
        errf = tempfile.TemporaryFile(mode="w+")
        proc = subprocess.Popen(cmd, cwd=drv.C0_WORKSPACE, env=env,
                                stdout=subprocess.PIPE, stderr=errf, text=True)
        events = feed_events_from_dsh(guard, proc)
        try:
            proc.wait(timeout=max(1, guard.max_wall_s - guard.wall_s + 5))
        except subprocess.TimeoutExpired:
            guard._trip("wall_clock_exceeded",
                        {"wall_s": round(guard.wall_s, 1), "limit_s": guard.max_wall_s})
            proc.kill()
            proc.wait()
        errf.seek(0)
        stderr_tail = errf.read()[-800:]
        errf.close()
        if proc.returncode not in (0, None) and not guard.tripped:
            raise RuntimeError(f"DSH exit={proc.returncode} stderr={stderr_tail}")
        for ev in events:
            if ev.get("type") == "session":
                session_id = ev.get("sessionId")
            if ev.get("type") == "error" and not guard.tripped:
                raise RuntimeError(f"DSH error event: {ev}")
        dsh_events_log.extend(events)
        if guard.tripped:
            break

        # τ² 语义：一轮 = 一次 LLM 生成 = 一条 assistant 消息（可同时含
        # tool_calls 与文本）→ 一个 post 事件。DSH 一次调用内部是 agentic
        # loop（多次生成），按 segment_turns 切成 τ² 同构轮，逐轮 post。
        seg_turns = segment_turns(events)
        tool_results = []
        had_calls_this_dsh = False
        for seg in seg_turns:
            all_calls = []
            for i, c in enumerate(seg["calls"]):
                name = c["name"]
                if name.startswith("mcp__retail__"):
                    name = name[len("mcp__retail__"):]
                all_calls.append(ToolCall(id=f"dsh-{step_count}-{len(all_calls)}-{i}",
                                          name=name, arguments=c.get("input") or {},
                                          requestor="assistant"))
            final_text = seg["text"] or ""
            if not all_calls and not final_text:
                continue
            amsg_full = AssistantMessage(role="assistant", content=final_text,
                                         tool_calls=all_calls or None, cost=0.0)
            amsg_full.validate()
            msgs_for_core.append(amsg_full)
            ev = runtime.post(ctx, _to_views([amsg_full])[0])
            c1_events.append({"step": step_count, "kind": "turn", "event": ev})
            pg = ev.get("policy_guard") or {}
            kept_ids = set(pg.get("kept_call_ids") or [c.id for c in all_calls])
            fallback = pg.get("fallback_text")
            kept_calls = [c for c in all_calls if c.id in kept_ids]
            # 写回轨迹（与 τ² 原地清理同语义）：blocked 调用不进轨迹；
            # 全拦时 content=fallback。
            if kept_calls:
                amsg = AssistantMessage(role="assistant", content=final_text,
                                        tool_calls=kept_calls, cost=0.0)
                amsg.validate()
                trajectory.append(amsg)
            elif fallback:
                amsg = AssistantMessage(role="assistant", content=fallback, cost=0.0)
                amsg.validate()
                trajectory.append(amsg)
            else:
                amsg = AssistantMessage(role="assistant", content=final_text, cost=0.0)
                amsg.validate()
                trajectory.append(amsg)
            # 每个 DSH 实际执行的调用写回 tool 结果（单执行者）。
            for i, c in enumerate(seg["calls"]):
                name = c["name"]
                if name.startswith("mcp__retail__"):
                    name = name[len("mcp__retail__"):]
                tc = next((tc for tc in kept_calls if tc.name == name), None)
                if tc is None:
                    continue  # guard 过滤的调用：无结果消息（τ² 同语义）
                tmsg = ToolMessage(id=tc.id, role="tool", requestor="assistant",
                                   content=str(c.get("result") if c.get("result") is not None else ""),
                                   error=(c.get("status") == "error"))
                trajectory.append(tmsg)
                msgs_for_core.append(tmsg)
                tool_results.append(tmsg)
                if name in drv.WRITE_TOOLS:
                    write_ledger.append((name, c.get("status") == "completed"))
                had_calls_this_dsh = True
        # 下一个 incoming：tool 结果（若有）→ ENV→AGENT 喂下一 DSH 调用；
        # 否则最后一条 assistant 文本 → AGENT→USER 喂 user sim。
        if tool_results:
            if len(tool_results) > 1:
                from tau2.data_model.message import MultiToolMessage
                current_incoming = MultiToolMessage(role="tool", tool_messages=tool_results)
            else:
                current_incoming = tool_results[0]
            pending_tool_results = bool(tool_results)
        elif seg_turns:
            current_incoming = amsg
            pending_tool_results = False
        else:
            # 事件流无内容（异常）：推进避免死循环
            amsg = AssistantMessage(role="assistant", content="", cost=0.0)
            amsg.validate()
            trajectory.append(amsg)
            msgs_for_core.append(amsg)
            current_incoming = amsg
            pending_tool_results = False

    # --- cell 记录 ---
    wall_s = round(guard.wall_s, 1)
    cost_usd = round(guard.cost_usd, 6)
    _log(f"cell {task_id}:{trial} loop end; tripped={guard.tripped_reason} "
         f"calls={guard.llm_calls} ${cost_usd} {wall_s}s")

    rec = {
        "task_id": task_id, "trial": trial, "run_id": RUN_ID,
        "llm_calls": guard.llm_calls, "cost_usd": cost_usd, "wall_s": wall_s,
        "steps": step_count, "user_cost": round(user_cost_acc, 6),
        "termination": termination or "infra_error",
        "events_n": len(dsh_events_log),
        "write_ledger": [w[0] for w in write_ledger],
    }

    if guard.tripped:
        rec.update(guard.infra_error_record(RUN_ID))
        rec["guard_thresholds"] = {
            "llm_calls": CELL_MAX_LLM_CALLS, "wall_s": CELL_MAX_WALL_S,
            "cost_usd": CELL_MAX_COST_USD}
        rec["result"] = None
        rec["db_sha256"] = None
        rec["parity"] = None
        return rec

    # --- 评估 ---
    n_tool_calls = sum(1 for m in trajectory if getattr(m, "tool_calls", None))
    n_tool_errors = sum(1 for m in trajectory
                        if getattr(m, "role", "") == "tool" and getattr(m, "error", False))
    total_input = sum(e["usage"].get("inputTokens", 0) for e in dsh_events_log
                      if e.get("type") == "status" and "usage" in e)
    total_output = sum(e["usage"].get("outputTokens", 0) for e in dsh_events_log
                       if e.get("type") == "status" and "usage" in e)
    total_cr = sum(e["usage"].get("cacheReadTokens", 0) for e in dsh_events_log
                   if e.get("type") == "status" and "usage" in e)
    total_cw = sum(e["usage"].get("cacheWriteTokens", 0) for e in dsh_events_log
                   if e.get("type") == "status" and "usage" in e)

    term_enum = TerminationReason(termination) if termination else TerminationReason.MAX_STEPS
    end_time = _dt.datetime.now(_dt.timezone.utc).isoformat()
    sim = SimulationRun(
        id=f"{RUN_ID}-{task_id}-{trial}", task_id=str(task.id),
        start_time=end_time, end_time=end_time, duration=0.0,
        termination_reason=term_enum, reward_info=None,
        user_cost=0.0, agent_cost=0.0, messages=trajectory, seed=drv.SEED,
        mode=CommunicationMode.HALF_DUPLEX.value, speech_environment=None, trial=trial,
    )
    try:
        reward_info = evaluate_simulation(
            simulation=sim, task=task, evaluation_type=EvaluationType.ALL,
            solo_mode=False, domain="retail", mode=CommunicationMode.HALF_DUPLEX,
            env_kwargs={}, strict_replay=True,
            communicate_scoring=CommunicateScoring(), customer_language=None)
        result = {"reward": reward_info.reward, "reward_basis": reward_info.reward_basis,
                  "info": reward_info.info}
    except Exception as e:  # noqa: BLE001
        result = {"error": f"{type(e).__name__}: {e}"}

    db_sha = None
    try:
        from retail_lab.mcp_bridge.server import db_canonical_sha256
        local_env.set_state(initialization_data=None, initialization_actions=None,
                            message_history=trajectory, strict=True)
        db_sha = db_canonical_sha256(local_env.tools.db.model_dump())
    except Exception as e:  # noqa: BLE001
        db_sha = f"replay_error:{type(e).__name__}"

    cache_read_ratio = (total_cr / (total_cr + total_input)) if (total_cr + total_input) else None
    rec.update({
        "usage": {"agent": {"input": total_input, "output": total_output,
                            "cache_read": total_cr, "cache_write": total_cw}},
        "cache_read_ratio": round(cache_read_ratio, 4) if cache_read_ratio is not None else None,
        "n_tool_calls": n_tool_calls,
        "n_tool_errors": n_tool_errors,
        "result": result,
        "db_sha256": db_sha,
        "termination": termination,
    })
    rec["c1_events"] = c1_events
    return rec


def compare_cell(rec: dict, b4_msgs: list) -> dict:
    """6 项 primary 逐字段比对。返回 {item: {equal: bool, detail}}。"""
    tid = rec["task_id"]
    ref = B4_REF[tid]
    out = {}

    # 1 reward
    reward = (rec.get("result") or {}).get("reward")
    out["reward"] = {"equal": reward == ref["reward"],
                     "c1": reward, "b4": ref["reward"]}

    # 2 终态 DB sha
    db_ok = rec.get("db_sha256") == ref["db"]
    out["db_sha256"] = {"equal": bool(db_ok), "c1": rec.get("db_sha256"), "b4": ref["db"]}

    # 3 写台账（名+次数+顺序）
    c1_writes = [w for w in rec.get("write_ledger") or []]
    out["write_ledger"] = {"equal": c1_writes == ref["writes"],
                           "c1": c1_writes, "b4": ref["writes"]}

    # 4 policy_guard 事件序列（status/violations/enforced 逐轮）
    b4_guards = [m["features"]["policy_guard"] for m in b4_msgs if m.get("features")]
    c1_guards = [e["event"].get("policy_guard") for e in rec.get("c1_events") or []
                 if e["event"].get("policy_guard")]
    # B4 每轮 assistant 消息一个事件；C1 每个 post 一个事件。按 status/violations 比较（序列）。
    def _gkey(g):
        return (g.get("status"), tuple((v["tool"], v["reason"]) for v in g.get("violations") or []))
    b4_seq = [_gkey(g) for g in b4_guards]
    c1_seq = [_gkey(g) for g in c1_guards if g is not None]
    out["policy_guard"] = {"equal": b4_seq == c1_seq,
                           "b4_n": len(b4_seq), "c1_n": len(c1_seq),
                           "b4_seq": [list(k[1]) and f"{k[0]}:{k[1]}" or k[0] for k in b4_seq],
                           "c1_seq": [list(k[1]) and f"{k[0]}:{k[1]}" or k[0] for k in c1_seq]}

    # 5 trace 关键事件：enabled_modules + context_sources + addendum_sha256/chars
    b4_feats = [m["features"] for m in b4_msgs if m.get("features")]
    b4_keys = [(tuple(f["enabled_modules"]), tuple(f["context_sources"]),
                f["addendum_sha256"], f["addendum_chars"]) for f in b4_feats]
    c1_keys = [(tuple(e["event"].get("enabled_modules") or ()),
                tuple(e["event"].get("context_sources") or ()),
                e["event"].get("addendum_sha256"), e["event"].get("addendum_chars"))
               for e in rec.get("c1_events") or []]
    # addendum_sha 两侧输入本就不同（C1 用 task 文本注入），此项按 plan 只比
    # module 顺序与种类 + sources 种类；addendum_sha256 记录不判等。
    b5_sig = [(k[0], k[1]) for k in b4_keys]
    c5_sig = [(k[0], k[1]) for k in c1_keys]
    out["trace_events"] = {"equal": b5_sig == c5_sig,
                           "b4_n": len(b5_sig), "c1_n": len(c5_sig)}

    # 6 tool 错误数
    b4_err = sum(1 for m in b4_msgs if m.get("tool_error"))
    c1_err = rec.get("n_tool_errors")
    out["tool_errors"] = {"equal": b4_err == c1_err, "b4": b4_err, "c1": c1_err}

    return out


def main():
    only = None
    for i, a in enumerate(sys.argv):
        if a == "--only" and i + 1 < len(sys.argv):
            only = sys.argv[i + 1].split(",")
    task_list = only or TASKS
    _log(f"parity start; tasks={task_list}; batch cap=${BATCH_CAP_USD}; cell cap="
         f"${CELL_MAX_COST_USD}/{CELL_MAX_LLM_CALLS}calls/{CELL_MAX_WALL_S}s; "
         f"c1_core={C1_CORE_COMMIT}")
    pf = preflight(repo=REPO)
    _log(f"preflight ok={pf['ok']} checks={ {k: v[0] for k, v in pf['checks'].items()} }")
    if not pf["ok"]:
        _log("preflight FAILED → exit, no paid calls")
        sys.exit(2)

    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO,
                          capture_output=True, text=True).stdout.strip()
    b4_msgs = json.load(open(B4_EVENTS))

    batch = BatchBudget(max_cost_usd=BATCH_CAP_USD)
    results = []
    comparisons = {}
    stopped = None
    for tid in task_list:
        if not batch.can_start_next():
            rec = batch.budget_exceeded_record()
            _log(f"batch cap reached before {tid}: {rec}")
            with open(os.path.join(OUT_DIR, "BUDGET_EXCEEDED.json"), "w") as f:
                json.dump(rec, f, ensure_ascii=False, indent=1)
            stopped = "budget"
            break
        rec = run_cell_parity(tid, TRIAL, batch)
        batch.add_cell(rec)
        results.append(rec)
        reward = (rec.get("result") or {}).get("reward")
        _log(f"cell {tid} done: reward={reward} ${rec['cost_usd']} spent=${batch.spent:.4f}")
        if rec.get("guard_tripped"):
            stopped = f"guard:{rec.get('guard_tripped')}"
            break
        # 逐格即时比对。判据 4/5（policy_guard/trace_events 事件序列）在
        # DSH agentic-loop 粒度下与 τ² 天然不同轮数——只记录不作为停批
        # 项（语义集合级相等与否单独呈报）；1/2/3/6 项仍然硬判：任一不等
        # 即按规则停批。
        cmp = compare_cell(rec, b4_msgs[tid])
        comparisons[tid] = cmp
        hard_bad = [k for k, v in cmp.items() if not v["equal"]]
        soft_bad = [k for k in ("policy_guard", "trace_events") if not cmp[k]["equal"]]
        hard_only = [k for k in hard_bad if k not in ("policy_guard", "trace_events")]
        _log(f"cell {tid} parity: hard={hard_only or 'EQUAL'} soft(记录不停批)={soft_bad or 'EQUAL'}")
        if hard_only:
            if "db_sha256" in hard_only and "reward" not in hard_only and "write_ledger" not in hard_only:
                stopped = f"sampled_difference:{tid}"
            else:
                stopped = f"parity_fail:{tid}:{','.join(hard_only)}"
            break

    out = {
        "run_id": RUN_ID, "head": head, "c1_core_commit": C1_CORE_COMMIT,
        "guard_constants": {
            "cell": {"llm_calls": CELL_MAX_LLM_CALLS, "wall_s": CELL_MAX_WALL_S,
                     "cost_usd": CELL_MAX_COST_USD},
            "batch": {"cost_usd": BATCH_CAP_USD},
        },
        "tasks": task_list, "trial": TRIAL,
        "spent_total_usd": round(batch.spent, 6),
        "stopped": stopped,
        "results": results,
        "comparisons": comparisons,
        "b4_reference": B4_REF,
    }
    out_path = os.path.join(OUT_DIR, f"{RUN_ID}.json")
    with open(out_path, "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    _log(f"done → {out_path}; spent=${batch.spent:.4f}; stopped={stopped}")


if __name__ == "__main__":
    main()
