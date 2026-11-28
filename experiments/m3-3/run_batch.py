#!/usr/bin/env python
"""M3-3 C0 重跑驱动（Chief 放行 m02865）：带三重闸的 5 条 batch。

与 c0_driver.run_cell 相同的评估链，外加：
  - guard.CellGuard 单 cell 三阈值（40 calls / 600s / $0.35）实时 kill；
  - guard.BatchBudget 批上限 $1.5（预估下一格超限即停）；
  - guard.preflight 跑前五查（不过退出，零付费）；
  - 每条记 task/trial、reward、$、cache_read 占比、llm_calls、wall_s、
    write_count、DB sha、route_source、三级判定输入。

用法：
  KARE_GATEWAY_KEY=... .venv/bin/python experiments/m3-3/run_batch.py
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
sys.path.insert(0, os.path.join(REPO, "src"))
sys.path.insert(0, os.path.join(REPO, "upstream", "tau2-bench", "src"))

from guard import (  # noqa: E402
    BatchBudget, CellGuard, preflight, feed_events_from_dsh,
    CELL_MAX_LLM_CALLS, CELL_MAX_WALL_S, CELL_MAX_COST_USD, BATCH_MAX_COST_USD,
)

RUN_ID = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-m3-3-c0-rerun"
OUT_DIR = os.path.join(REPO, "experiments", "m3-3")
LOG = os.path.join(REPO, "experiments", "m3-3-logs")
TASKS = ["0", "2", "3", "4", "5"]
TRIAL = 0

# B4 同 5 条 trial0 参考（m2-5-b4-rollout trace 实测，b30）
B4_REF = {
    "0": {"reward": 1.0, "db": "8ac5a3755895b65f8634734460833691302d7b71813f0d0be905dd57b2a90753", "writes": 1, "judge_nl": 0},
    "2": {"reward": 1.0, "db": "307220ab6b75e57d873eb1b72d7df84a2e38fdd8c44badc9e06bcb24934142c1", "writes": 1, "judge_nl": 1},
    "3": {"reward": 1.0, "db": "643e865d36f6577d0ebc146d9cdb9d18507f6f0e1473e232af4cf905c3780c3c", "writes": 1, "judge_nl": 1},
    "4": {"reward": 1.0, "db": "8bf79db2d1a59fbc2b9ea1232da7860c815ac0a013d9c88273ed200ffb3b44be", "writes": 2, "judge_nl": 1},
    "5": {"reward": 1.0, "db": "a6cc4626f48a175b3b4926f3949f35abdabd34908f45bb732433dcc88a198ec9", "writes": 1, "judge_nl": 0},
}


def _log(msg: str) -> None:
    print(f"[{RUN_ID}] {msg}", flush=True)
    os.makedirs(LOG, exist_ok=True)
    with open(os.path.join(LOG, f"{RUN_ID}.log"), "a") as f:
        f.write(msg + "\n")


def run_cell_guarded(task_id: str, trial: int, batch: BatchBudget) -> dict:
    """跑一个带三重闸的 cell。触闸 → infra_error 记录、不调 judge、不重试。"""
    sys.path.insert(0, os.path.join(REPO, "experiments", "m3-2"))
    import c0_driver as drv

    from tau2.domains.retail.environment import get_tasks
    tasks = {str(t.id): t for t in get_tasks()}
    task = tasks[task_id]
    guard = CellGuard(task_id, trial)
    _log(f"cell {task_id}:{trial} start; guard=({guard.max_llm_calls} calls / "
         f"{guard.max_wall_s}s / ${guard.max_cost_usd})")

    # 变体：事件级喂入 guard 的 run_dsh（替代 drv.run_dsh 的一次性等待）
    from retail_lab.agents.features import FeatureRuntime, load_feature_config
    from tau2.data_model.message import AssistantMessage, ToolMessage, ToolCall
    from tau2.data_model.simulation import SimulationRun, TerminationReason
    from tau2.data_model.semantic_communication import CommunicateScoring
    from tau2.evaluator.evaluator import evaluate_simulation, EvaluationType
    from tau2.orchestrator.modes import CommunicationMode
    from tau2.environment.tool import as_tool

    from retail_lab.judge import apply_judge_override
    apply_judge_override(args={"reasoning_effort": "low", "max_tokens": 1024,
                               "api_base": drv.GATEWAY})

    user_sim = drv.make_user_simulator(task)
    agent_prompt = drv.build_agent_prompt()
    from tau2.domains.retail.environment import get_environment
    local_env = get_environment()

    trajectory = [AssistantMessage(role="assistant", content="Hi! How can I help you today?", cost=0.0)]
    session_id = None
    termination = None
    step_count = 0
    user_cost_acc = 0.0
    dsh_events_log = []

    fcfg = load_feature_config("B4")
    runtime = FeatureRuntime(fcfg)
    tools = [as_tool(t) for t in local_env.get_tools()]

    current_incoming = trajectory[0]
    user_state = user_sim.get_init_state()
    agent_msgs_for_prepare: list = []

    from tau2.user.user_simulator import UserSimulator

    while termination is None and not guard.tripped:
        step_count += 1
        if step_count > drv.MAX_STEPS:
            termination = TerminationReason.MAX_STEPS.value
            break
        user_msg, user_state = user_sim.generate_next_message(current_incoming, user_state)
        user_msg.validate()
        user_cost_acc += float(getattr(user_msg, "cost", 0.0) or 0.0)
        if UserSimulator.is_stop(user_msg):
            termination = TerminationReason.USER_STOP.value
            trajectory.append(user_msg)
            break
        trajectory.append(user_msg)
        agent_msgs_for_prepare.append(user_msg)

        addendum, ctx = runtime.prepare(
            list(agent_msgs_for_prepare), tools, drv.agent_prompt_domain_policy(), str(task.id))

        task_text = drv.build_task_text(agent_prompt, addendum, user_msg.content,
                                        first_round=(session_id is None))
        # --- DSH 调用（流式喂 guard）---
        import tempfile
        cmd = [drv.NODE, drv.DSH_BIN, "--profile", "headless", "--json"]
        if session_id:
            cmd += ["--session-id", session_id]
        cmd.append(task_text)
        env = dict(os.environ)
        env["DSH_HOME"] = drv.DSH_HOME
        # stdout 走 pipe 逐行喂 guard；stderr 落临时文件
        errf = tempfile.TemporaryFile(mode="w+")
        proc = subprocess.Popen(cmd, cwd=drv.C0_WORKSPACE, env=env,
                                stdout=subprocess.PIPE, stderr=errf, text=True)
        events = feed_events_from_dsh(guard, proc)
        # 等待进程结束（guard kill 后也 wait 回收）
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
        if proc.returncode not in (0, None) and not guard.tripped and proc.returncode != 0:
            raise RuntimeError(f"DSH exit={proc.returncode} stderr={stderr_tail}")
        for ev in events:
            if ev.get("type") == "session":
                session_id = ev.get("sessionId")
            if ev.get("type") == "error" and not guard.tripped:
                raise RuntimeError(f"DSH error event: {ev}")
        dsh_events_log.extend(events)
        if guard.tripped:
            break

        turn = drv.extract_agent_turn(events)
        if turn["calls"]:
            for i, c in enumerate(turn["calls"]):
                name = c["name"]
                if name.startswith("mcp__retail__"):
                    name = name[len("mcp__retail__"):]
                tc = ToolCall(id=f"dsh-{(session_id or 'x')[:8]}-{step_count}-{i}",
                              name=name, arguments=c.get("input") or {}, requestor="assistant")
                amsg = AssistantMessage(role="assistant", content="", tool_calls=[tc], cost=0.0)
                amsg.validate()
                trajectory.append(amsg)
                tmsg = ToolMessage(id=tc.id, role="tool", requestor="assistant",
                                   content=str(c.get("result") if c.get("result") is not None else ""),
                                   error=(c.get("status") == "error"))
                trajectory.append(tmsg)
                agent_msgs_for_prepare.extend([amsg, tmsg])
        final_text = turn["final_text"] or ""
        agent_reply = AssistantMessage(role="assistant", content=final_text, cost=0.0)
        agent_reply.validate()
        runtime.post(ctx, agent_reply)
        trajectory.append(agent_reply)
        agent_msgs_for_prepare.append(agent_reply)
        current_incoming = agent_reply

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
    }

    if guard.tripped:
        rec.update(guard.infra_error_record(RUN_ID))
        rec["guard_thresholds"] = {
            "llm_calls": CELL_MAX_LLM_CALLS, "wall_s": CELL_MAX_WALL_S,
            "cost_usd": CELL_MAX_COST_USD}
        rec["usage"] = None
        rec["result"] = None
        rec["db_sha256"] = None
        rec["write_count"] = None
        rec["route_source"] = None
        return rec

    # --- 评估（未触闸才调 judge）---
    n_tool_calls = sum(1 for m in trajectory if getattr(m, "tool_calls", None))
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

    # DB 终态 sha + write_count：bridge 进程持有真实执行 env（单执行者），
    # 但驱动与 bridge 是两个进程（DSH 是 bridge 父进程），驱动侧用
    # evaluate_simulation 内部已做 strict 重放校验；DB 终态对比走三级判定，
    # 这里补一个「驱动侧 predicted DB」：local_env 重放轨迹后取 model_dump 的
    # canonical sha（与 bridge db_canonical_sha256 同口径）。
    # set_state 签名：(initialization_data, initialization_actions, message_history, strict)
    # （tau2 environment.py:293-410）—— 前两个位置参数必须显式传 None。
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
        "result": result,
        "db_sha256": db_sha,
        "termination": termination,
    })
    return rec


def main():
    _log(f"rerun start; batch cap=${BATCH_MAX_COST_USD}; cell cap="
         f"${CELL_MAX_COST_USD}/{CELL_MAX_LLM_CALLS}calls/{CELL_MAX_WALL_S}s")
    pf = preflight(repo=REPO)
    _log(f"preflight ok={pf['ok']} checks={ {k: v[0] for k, v in pf['checks'].items()} }")
    if not pf["ok"]:
        _log("preflight FAILED → exit, no paid calls")
        sys.exit(2)

    batch = BatchBudget()
    results = []
    for tid in TASKS:
        if not batch.can_start_next():
            rec = batch.budget_exceeded_record()
            _log(f"batch cap reached before {tid}: {rec}")
            with open(os.path.join(OUT_DIR, "BUDGET_EXCEEDED.json"), "w") as f:
                json.dump(rec, f, ensure_ascii=False, indent=1)
            break
        rec = run_cell_guarded(tid, TRIAL, batch)
        batch.add_cell(rec)
        results.append(rec)
        _log(f"cell {tid} done: reward="
             + str((rec.get("result") or {}).get("reward"))
             + f" ${rec['cost_usd']} spent=${batch.spent:.4f}")

    out = {
        "run_id": RUN_ID,
        "head": subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO,
                               capture_output=True, text=True).stdout.strip(),
        "guard_constants": {
            "cell": {"llm_calls": CELL_MAX_LLM_CALLS, "wall_s": CELL_MAX_WALL_S,
                     "cost_usd": CELL_MAX_COST_USD},
            "batch": {"cost_usd": BATCH_MAX_COST_USD},
        },
        "tasks": TASKS, "trial": TRIAL,
        "spent_total_usd": round(batch.spent, 6),
        "guard_tripped": batch.guard_tripped,
        "results": results,
        "b4_ref": B4_REF,
    }
    out_path = os.path.join(OUT_DIR, f"{RUN_ID}.json")
    with open(out_path, "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    _log(f"done → {out_path}; spent=${batch.spent:.4f}; tripped={batch.guard_tripped}")


if __name__ == "__main__":
    main()
