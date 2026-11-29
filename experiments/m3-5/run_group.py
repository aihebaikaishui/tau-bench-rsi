#!/usr/bin/env python
"""M3-5 C 组 runner：C1 中性 core 在 Test50 × 3 trials = 150 格。

- 复用 m3-4 run_parity 的 cell 逻辑（DshRuntime + segment_turns + guard
  流式喂入 + evaluate_simulation + set_state strict 重放）。
- 无 B4 比对（C 组是正式对照，不逐格停批；reward 分布事后出）。
- 逐格 JSON 落盘（Reviewer M62-1）：每格完成即写
  experiments/m3-5/cells/<run_id>-<task>-<trial>.json，崩溃不丢已完成格。
- guard：cell $0.55/45 calls/900s；batch $30。
- 任一格触闸或 infra → 停批，不重试，不合并半成品。
"""
import datetime as _dt
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "experiments", "m3-4"))
sys.path.insert(0, os.path.join(REPO, "experiments", "m3-3"))
sys.path.insert(0, os.path.join(REPO, "experiments", "m3-2"))
sys.path.insert(0, os.path.join(REPO, "src"))
sys.path.insert(0, os.path.join(REPO, "upstream", "tau2-bench", "src"))

from guard import (  # noqa: E402
    BatchBudget, CellGuard, preflight, feed_events_from_dsh,
)
from run_parity import segment_turns  # noqa: E402  # m3-4 已复核实现，单一来源
import c0_driver as drv  # noqa: E402

_DSH_ERR_PREFIX = "Error: "


def _normalize_error_text(raw: str) -> tuple[str, str | None]:
    """DSH isError 工具文本归一化：剥离恰好一层 DSH 客户端包装前缀。

    背景：bridge 在 wire 上发单前缀 `Error: <msg>`（τ² environment.py:488 同构），
    DSH 客户端对 isError:true 的文本块再包一层 `Error: `（会话存档实测
    `Error: Error: Non-delivered order cannot be returned`）。轨迹重放时 τ²
    get_response 对工具异常只产单前缀，若不剥离会导致 strict 比较失败
    （task19 reward=None 的直接原因）。

    规则：
    - 仅对 status=="error" 的工具结果应用；
    - 剥离规则：content 以 "Error: Error: " 开头 → 去掉最前面一层；
    - 只剥一层，且仅当剩余部分仍以 "Error: " 开头（保证剥的是 DSH 包装层
      而不是工具自身的单前缀）；
    - 其他情形原样返回；
    - 返回 (normalized, raw)，raw 保留原始文本写入 cell JSON 的
      tool_error_raw 字段（若发生剥离）。

    校验断言：raw="Error: Error: X" → ("Error: X", raw)；
    raw="Error: X" → ("Error: X", None)（无剥离，raw 不记录）；
    raw 非 "Error: " 开头 → (raw, None)。
    """
    if isinstance(raw, str) and raw.startswith("Error: Error: "):
        return raw[len("Error: "):], raw
    return raw, None


RUN_ID = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-m3-5-c-group"
OUT_DIR = os.path.join(REPO, "experiments", "m3-5")
CELLS_DIR = os.path.join(OUT_DIR, "cells")
LOG = os.path.join(REPO, "experiments", "m3-5-logs")
TEST50_FILE = os.path.join(REPO, "data", "splits", "retail50", "test.json")
TRIALS = 3
# Chief 放行裁定（m01002，2026-11-28）：C 组硬停 $27.8（非 $30）；单格 guard $0.35/40 calls/600s。
# Chief 裁定 A（2026-11-29 01:31，cell 30:0 触闸后）：单格成本上限 $0.35 → $0.45。
# 依据：task 30 合法长任务 $0.3667 超 $0.0167；已跑 14 格 p90 $0.243/max $0.256，
# $0.45 保留护栏且不反复打断；批硬停 $27.8 不变；gate-c0 仍维持 $0.35。
# Chief 裁定（2026-11-29 07:05，用户批「1」）：本批批硬停 $27.8 → $29.0，仅此一批
#（跑满剩余 4 格 104:2/105:2/107:2/112:2）；C 组分项 cap 仍 $30、不挪九维；
# 剩余 4 格合计新增花费硬停 $1.6，超即停按实际完成数结批。
BATCH_CAP_USD = 29.0
CELL_CAP_USD = 0.45
CELL_MAX_CALLS = 40
CELL_MAX_WALL = 600.0
# C0 门禁复用（Chief 22:44 派单）：--gate-c0 时 cap $1.5、单格 $0.35/40 calls/600s
GATE_C0 = "--gate-c0" in sys.argv
if GATE_C0:
    BATCH_CAP_USD = 1.5
    CELL_CAP_USD = 0.35
C1_CORE_COMMIT = "50bf8d1"
# 作废格跳过表：R24 21 格与 gate 败格永不重跑（不进 150 分母）。
# Chief 裁定（2026-11-29 01:53）：30:0 撤销作废、放行补跑一次（$0.45/40/600 下，
# 再触闸记 0 分）；42:0 死循环记 0 分不作废不重跑。此表当前为空。
VOID_SKIP = set()

# M3-6 九维（Chief 2026-11-29 08:08 派单）：可选 trace.jsonl 追加输出。
# 置为文件路径后，run_cell 每格把 trajectory 序列化成 m0-4-schema 的
# message + reward 记录（与 B4 devreg rollout trace 字段对齐），供
# experiments/m2-5/nine_dim_m2.py C 臂消费。None = 不写（M3-5 原行为）。
TRACE_OUT = None


def _msg_to_trace_record(m, task_id: str, trial: int, run_id: str) -> dict:
    """tau2 消息对象 → m0-4-schema message 记录（字段名与 B4 rollout 对齐）。"""
    role = getattr(m, "role", "")
    rec = {
        "record_kind": "message", "task_id": task_id, "trial": trial,
        "turn_idx": getattr(m, "turn_idx", None),
        "role": role,
        "content": getattr(m, "content", None),
        "tool_calls": None, "tool_call_id": None, "tool_error": None,
        "execution_status": getattr(m, "execution_status", None),
        "usage": None, "usage_raw": None,
        "generation_time_seconds": getattr(m, "generation_time_seconds", None),
        "timestamp": getattr(m, "timestamp", None),
        "cost_usd": getattr(m, "cost", None),
        "upstream_cost_usd": None, "price_table_version": None,
        "gateway": None, "run_id": run_id,
    }
    if role == "assistant":
        rec["actor"] = "agent"
        tcs = getattr(m, "tool_calls", None)
        if tcs:
            rec["tool_calls"] = [
                {"id": tc.id, "name": tc.name, "arguments": tc.arguments,
                 "requestor": "assistant"} for tc in tcs]
    elif role == "user":
        rec["actor"] = "user_simulator"
    elif role == "tool":
        rec["actor"] = "environment"
        rec["tool_call_id"] = getattr(m, "id", None)
        rec["tool_error"] = bool(getattr(m, "error", False))
    return rec


def _append_trace(trajectory, task_id, trial, run_id, result, termination) -> None:
    """把一格的 message + reward 记录追加到 TRACE_OUT（仅当启用）。"""
    if not TRACE_OUT:
        return
    recs = [_msg_to_trace_record(m, task_id, trial, run_id) for m in trajectory]
    recs.append({
        "record_kind": "reward", "task_id": task_id, "trial": trial,
        "run_id": run_id, "evaluated": bool(result and "reward" in (result or {})),
        "reward": (result or {}).get("reward"),
        "reward_basis": (result or {}).get("reward_basis"),
        "termination_reason": termination,
    })
    with open(TRACE_OUT, "a") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

# Test50 任务 ID 列表（FROZEN，与 A-002/B4 一致）


def _load_test50() -> list:
    with open(TEST50_FILE) as f:
        spec = json.load(f)
    assert spec.get("status") == "FROZEN", "test.json must be FROZEN"
    return [str(t) for t in spec["task_ids"]]


def _log(msg: str) -> None:
    print(f"[{RUN_ID}] {msg}", flush=True)
    os.makedirs(LOG, exist_ok=True)
    with open(os.path.join(LOG, f"{RUN_ID}.log"), "a") as f:
        f.write(msg + "\n")


def _to_views(messages) -> list:
    from retail_lab.dsh_core import MessageView, ToolCallView
    out = []
    for m in messages:
        role = getattr(m, "role", None)
        if role == "assistant":
            tcs = [ToolCallView(id=c.id, name=c.name, arguments=c.arguments)
                   for c in (getattr(m, "tool_calls", None) or [])]
            out.append(MessageView(role="assistant", content=m.content, tool_calls=tcs))
        elif role == "user":
            out.append(MessageView(role="user", content=m.content))
        elif role == "tool":
            out.append(MessageView(role="tool", content=m.content,
                                   tool_call_id=m.id, is_error=bool(m.error)))
    return out


def _tool_results_text(msg) -> str:
    parts = []
    tms = getattr(msg, "tool_messages", None) or [msg]
    for tm in tms:
        parts.append(f"[tool result] {tm.content}")
    return "\n".join(parts)


def run_cell(task_id: str, trial: int, batch: BatchBudget) -> dict:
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
    guard = CellGuard(task_id, trial, max_llm_calls=CELL_MAX_CALLS,
                      max_wall_s=CELL_MAX_WALL, max_cost_usd=CELL_CAP_USD)
    _log(f"cell {task_id}:{trial} start; guard=({guard.max_llm_calls} calls / "
         f"{guard.max_wall_s}s / ${guard.max_cost_usd})")

    apply_judge_override(args={"reasoning_effort": "low", "max_tokens": 1024,
                               "api_base": drv.GATEWAY})

    # 方案 A 接线（Chief 22:27 指令）：状态目录按 run_id 隔离；新 (task,trial)
    # 开跑前 reset_task_state，防止回灌旧 run / 旧 trial 的状态。
    from retail_lab.mcp_bridge.server import RetailBridge
    state_dir = os.path.join(OUT_DIR, "state", RUN_ID)
    os.makedirs(state_dir, exist_ok=True)
    os.environ["RETAIL_MCP_STATE_DIR"] = state_dir
    # R63-3：进程内显式设路由，不依赖外层 shell export。
    os.environ["RETAIL_MCP_TASK"] = f"{task_id}:{trial}"
    # MCP attach 间歇失败（门禁 cell 2/3/4 实证）：bridge 冷启动时 litellm 拉远端
    # 价格表最多 +12s 且随网络波动，DSH startupTimeoutMs=30000 内偶发超时 →
    # retail 工具整组不挂载。改用本地备份价表，启动稳定 ~2s。
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    # 零成本硬门禁：付费调用前直接以 stdio 起 bridge，确认 16 工具可同步。
    import subprocess as _sp, json as _json  # noqa: PLC0415
    _probe_env = dict(os.environ)
    _probe = _sp.Popen(
        [".venv/bin/python", "-m", "retail_lab.mcp_bridge"],
        cwd=REPO, stdin=_sp.PIPE, stdout=_sp.PIPE, text=True, env=_probe_env)
    try:
        _probe.stdin.write(_json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                        "clientInfo": {"name": "gate", "version": "0"}}}) + "\n")
        _probe.stdin.write(_json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}) + "\n")
        _probe.stdin.flush()
        _n = None
        for _ in range(2):
            _line = _probe.stdout.readline()
            if not _line.strip():
                # bridge 提前关闭 stdout 同样按 attach 失败处理（0 成本 abort）
                _n = -1
                break
            _r = _json.loads(_line)
            if _r.get("id") == 2:
                _n = len(_r.get("result", {}).get("tools", []))
        if _n != 16:
            # Chief m01002-3：挂不上 → abort 该格、0 成本、记 infra，不烧钱。
            _log(f"cell {task_id}:{trial} MCP preflight FAILED: tools/list={_n} != 16 → abort cell (infra)")
            return {"task_id": task_id, "trial": trial, "run_id": RUN_ID,
                    "llm_calls": 0, "cost_usd": 0.0, "wall_s": 0.0, "steps": 0,
                    "termination": "mcp_preflight_failed", "n_tool_calls": 0,
                    "write_ledger": [], "write_ledger_ok": [], "tool_call_seq": [],
                    "normalized_errors": [], "result": {"reward": None, "reward_basis": "mcp_preflight_failed"}}
        _log(f"cell {task_id}:{trial} MCP preflight ok: 16 retail tools via stdio")
    finally:
        _probe.kill()
        _probe.wait()
    _rb = RetailBridge()
    _rb.reset_task_state(task_id, trial)
    del _rb
    _log(f"cell {task_id}:{trial} state_dir={state_dir} task_route={task_id}:{trial} reset ok")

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
    write_ledger = []
    dsh_retries = 0   # 网关 5xx 单次调用级重试计数（逐格记录）
    tool_call_seq = []   # 全部调用名序列（报告用，含 guard 过滤前的）
    normalized_errors = []  # 双前缀归一化记录（raw 保留，见 _normalize_error_text）

    fcfg = load_feature_config("B4")
    runtime = DshRuntime(fcfg)

    current_incoming = trajectory[0]
    pending_tool_results = False
    user_state = user_sim.get_init_state()
    msgs_for_core: list = []

    proc = None
    while termination is None and not guard.tripped:
        step_count += 1
        if step_count > drv.MAX_STEPS:
            termination = TerminationReason.MAX_STEPS.value
            break
        if pending_tool_results:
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

        addendum, ctx = runtime.prepare(_to_views(msgs_for_core), domain_policy, str(task.id))
        task_text = drv.build_task_text(
            agent_prompt, addendum,
            user_text if user_text is not None else _tool_results_text(current_incoming),
            first_round=(session_id is None))

        import tempfile
        cmd = [drv.NODE, drv.DSH_BIN, "--profile", "headless", "--json"]
        if session_id:
            cmd += ["--session-id", session_id]
        cmd.append(task_text)
        env = dict(os.environ)
        env["DSH_HOME"] = drv.DSH_HOME
        errf_path = os.path.join(OUT_DIR, "dsh-stderr", f"{RUN_ID}-{task_id}-{trial}-{len(dsh_events_log)}.log")
        os.makedirs(os.path.dirname(errf_path), exist_ok=True)
        errf = open(errf_path, "w+")
        proc = subprocess.Popen(cmd, cwd=drv.C0_WORKSPACE, env=env,
                                stdout=subprocess.PIPE, stderr=errf,
                                text=True, bufsize=1)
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
            if ("SERVER: 502" in stderr_tail or "SERVER: 5" in stderr_tail[:200]) \
                    and dsh_retries < 2:
                # 上游网关瞬时 5xx（实测 SSL EOF）：同一 session 重试一次。
                # 502 是握手层失败，未到达模型，session log 无 usage 即未计费。
                dsh_retries += 1
                _log(f"cell {task_id}:{trial} DSH exit={proc.returncode} "
                     f"(gateway 5xx) → retry #{dsh_retries} (same session)")
                continue
            raise RuntimeError(f"DSH exit={proc.returncode} stderr={stderr_tail}")
        for ev in events:
            if ev.get("type") == "session":
                session_id = ev.get("sessionId")
        dsh_events_log.extend(events)
        if guard.tripped:
            break

        seg_turns = segment_turns(events)
        tool_results = []
        for seg in seg_turns:
            all_calls = []
            for i, c in enumerate(seg["calls"]):
                name = c["name"]
                if name.startswith("mcp__retail__"):
                    name = name[len("mcp__retail__"):]
                all_calls.append(ToolCall(id=f"dsh-{step_count}-{len(all_calls)}-{i}",
                                          name=name, arguments=c.get("input") or {},
                                          requestor="assistant"))
                tool_call_seq.append(name)
            final_text = seg["text"] or ""
            if not all_calls and not final_text:
                continue
            amsg_full = AssistantMessage(role="assistant", content=final_text,
                                         tool_calls=all_calls or None, cost=0.0)
            amsg_full.validate()
            msgs_for_core.append(amsg_full)
            ev = runtime.post(ctx, _to_views([amsg_full])[0])
            pg = ev.get("policy_guard") or {}
            kept_ids = set(pg.get("kept_call_ids") or [c.id for c in all_calls])
            fallback = pg.get("fallback_text")
            kept_calls = [c for c in all_calls if c.id in kept_ids]
            if kept_calls:
                amsg = AssistantMessage(role="assistant", content=final_text,
                                        tool_calls=kept_calls, cost=0.0)
            elif fallback:
                amsg = AssistantMessage(role="assistant", content=fallback, cost=0.0)
            else:
                amsg = AssistantMessage(role="assistant", content=final_text, cost=0.0)
            amsg.validate()
            trajectory.append(amsg)
            for i, c in enumerate(seg["calls"]):
                name = c["name"]
                if name.startswith("mcp__retail__"):
                    name = name[len("mcp__retail__"):]
                tc = next((tc for tc in kept_calls if tc.name == name), None)
                if tc is None:
                    continue
                raw_result = str(c.get("result") if c.get("result") is not None else "")
                is_err = (c.get("status") == "error")
                norm_result, raw_stripped = _normalize_error_text(raw_result) if is_err else (raw_result, None)
                if raw_stripped is not None:
                    normalized_errors.append({"call_id": tc.id, "tool": name,
                                              "raw": raw_stripped, "normalized": norm_result})
                tmsg = ToolMessage(id=tc.id, role="tool", requestor="assistant",
                                   content=norm_result,
                                   error=is_err)
                trajectory.append(tmsg)
                msgs_for_core.append(tmsg)
                tool_results.append(tmsg)
                if name in drv.WRITE_TOOLS:
                    write_ledger.append((name, c.get("status") == "completed"))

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
            amsg = AssistantMessage(role="assistant", content="", cost=0.0)
            amsg.validate()
            trajectory.append(amsg)
            msgs_for_core.append(amsg)
            current_incoming = amsg
            pending_tool_results = False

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
        "dsh_5xx_retries": dsh_retries,
        "write_ledger": [w[0] for w in write_ledger],
        "write_ledger_ok": [w[1] for w in write_ledger],
        "tool_call_seq": tool_call_seq,
        "normalized_errors": normalized_errors,
    }

    if guard.tripped:
        _append_trace(trajectory, task_id, trial, RUN_ID, None, "guard_" + str(guard.tripped))
        rec.update(guard.infra_error_record(RUN_ID))
        rec["guard_thresholds"] = {
            "llm_calls": CELL_MAX_CALLS, "wall_s": CELL_MAX_WALL,
            "cost_usd": CELL_CAP_USD}
        rec["result"] = None
        rec["db_sha256"] = None
        return rec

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
    _append_trace(trajectory, task_id, trial, RUN_ID, result, termination)
    return rec


def main():
    only_task = None
    only_trial = None
    for i, a in enumerate(sys.argv):
        if a == "--only-task" and i + 1 < len(sys.argv):
            only_task = sys.argv[i + 1]
        if a == "--only-trial" and i + 1 < len(sys.argv):
            only_trial = int(sys.argv[i + 1])

    tasks = _load_test50() if not GATE_C0 else ["0", "2", "3", "4", "5"]
    label = "C0-gate(5)" if GATE_C0 else f"C-group({len(tasks)}×{TRIALS}=150)"
    _log(f"{label} start; tasks={len(tasks)}; batch cap=${BATCH_CAP_USD}; "
         f"cell cap=${CELL_CAP_USD}/{CELL_MAX_CALLS}calls/{CELL_MAX_WALL}s; "
         f"c1_core={C1_CORE_COMMIT}; gate_c0={GATE_C0}")
    # preflight 需要一个可 parse 的路由样本；run_cell 内每格会按 (task,trial) 覆盖。
    os.environ.setdefault("RETAIL_MCP_TASK", f"{tasks[0]}:{0}")
    pf = preflight(repo=REPO)
    _log(f"preflight ok={pf['ok']} checks={ {k: v[0] for k, v in pf['checks'].items()} }")
    if not pf["ok"]:
        _log("preflight FAILED → exit, no paid calls")
        sys.exit(2)

    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO,
                          capture_output=True, text=True).stdout.strip()
    _log(f"exec HEAD={head}")

    os.makedirs(CELLS_DIR, exist_ok=True)
    batch = BatchBudget(max_cost_usd=BATCH_CAP_USD, next_cell_estimate_usd=CELL_CAP_USD)
    # 断点续跑：把已完成格的成本预载进 batch（跨 run 累计，防超 cap）
    import glob as _glob2
    for p in sorted(_glob2.glob(os.path.join(CELLS_DIR, "*.json"))):
        try:
            r = json.load(open(p))
            batch.spent += float(r.get("cost_usd", 0.0))
            batch.cells.append(r)
        except Exception:  # noqa: BLE001
            pass
    _log(f"resume preload: {len(batch.cells)} prior cells, spent=${batch.spent:.4f}")
    completed = 0
    failed = None
    _attach_fail_streak = 0
    for trial in ([0] if GATE_C0 else range(TRIALS)):
        if only_trial is not None and trial != only_trial:
            continue
        for tid in tasks:
            if only_task is not None and tid != only_task:
                continue
            # 断点续跑：任一 run_id 下已完成的格都跳过（RUN_ID 每次启动
            # 变化，不能只查本 run 的文件名）
            import glob as _glob
            prior = _glob.glob(os.path.join(CELLS_DIR, f"*-{tid}-{trial}.json"))
            # 作废格永不重跑（Chief 裁定 A 2026-11-29：30:0 触闸作废不重试；
            # 移入 void 目录后 cells/ 无文件，须在此显式拦截，防止断点
            # 续跑把作废格当未完成格重新付费）
            if (tid, trial) in VOID_SKIP:
                _log(f"cell {tid}:{trial} voided per ruling, skip (no retry)")
                continue
            cell_path = os.path.join(CELLS_DIR, f"{RUN_ID}-{tid}-{trial}.json")
            if prior:
                _log(f"cell {tid}:{trial} already on disk ({os.path.basename(prior[0])}), skip")
                continue
            if not batch.can_start_next():
                rec = batch.budget_exceeded_record()
                _log(f"batch cap reached before {tid}:{trial}: {rec}")
                with open(os.path.join(OUT_DIR, "BUDGET_EXCEEDED.json"), "w") as f:
                    json.dump(rec, f, ensure_ascii=False, indent=1)
                failed = "budget"
                break
            rec = run_cell(tid, trial, batch)
            batch.add_cell(rec)
            with open(cell_path, "w") as f:
                json.dump(rec, f, ensure_ascii=False, indent=1)
            completed += 1
            reward = (rec.get("result") or {}).get("reward")
            _log(f"cell {tid}:{trial} done: reward={reward} ${rec['cost_usd']} "
                 f"spent=${batch.spent:.4f} ({completed}/150)")
            # Chief 统一口径（2026-11-29 01:53）：cost/llm_calls/wall 触闸格 = 该 trial
            # 真实失败，记 0 分继续批（42:0 口径）；只有 attach 失败与 judge error 才
            # 属 infra 停批。runner 在此把触闸格就地改写 reward=0.0。
            if rec.get("guard_tripped") and reward is None:
                rec = json.load(open(cell_path))
                rec["result"] = {"reward": 0.0, "reward_basis": "guard_interrupt_scored_zero",
                                 "note": f"guard {rec.get('guard_tripped')} per Chief ruling "
                                         "2026-11-29: scored 0, batch continues"}
                rec["termination_reason"] = "guard_" + str(rec.get("guard_tripped"))
                json.dump(rec, open(cell_path, "w"), ensure_ascii=False, indent=1)
                _log(f"cell {tid}:{trial} guard trip scored 0.0 per ruling; batch continues")
            if rec.get("termination") == "infra_error" and not rec.get("guard_tripped"):
                failed = f"infra:{tid}:{trial}:{rec.get('termination')}"
                break
            # MCP attach 失败（preflight abort 的格 0 成本记 infra）连续两格 → 停批（Chief m01002-3）
            if rec.get("termination") == "mcp_preflight_failed":
                _attach_fail_streak += 1
                if _attach_fail_streak >= 2:
                    failed = f"attach_fail_streak2:{tid}:{trial}"
                    break
            else:
                _attach_fail_streak = 0
        if failed:
            break

    out = {
        "run_id": RUN_ID, "head": head, "c1_core_commit": C1_CORE_COMMIT,
        "guard_constants": {
            "cell": {"llm_calls": CELL_MAX_CALLS, "wall_s": CELL_MAX_WALL,
                     "cost_usd": CELL_CAP_USD},
            "batch": {"cost_usd": BATCH_CAP_USD},
        },
        "n_tasks": len(tasks), "trials": TRIALS, "seed": drv.SEED,
        "completed": completed, "failed": failed,
        "spent_total_usd": round(batch.spent, 6),
    }
    out_path = os.path.join(OUT_DIR, f"{RUN_ID}.json")
    with open(out_path, "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    _log(f"done → {out_path}; spent=${batch.spent:.4f}; failed={failed}")


if __name__ == "__main__":
    main()
