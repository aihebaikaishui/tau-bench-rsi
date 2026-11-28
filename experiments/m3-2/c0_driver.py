#!/usr/bin/env python
"""C0 驱动：DSH headless loop × tau2 retail 评估（ADR-0020 方案 A，M3-2/M3-3）。

每 (task,trial) 一个 cell：
  - bridge 进程（DSH 子进程，env RETAIL_MCP_TASK 固定路由）持有唯一 Environment（单执行者）。
  - user simulator（GLM-5/1024）产 user 消息。
  - DSH headless（K3/none/4096，--session-id 续 session）承载 agent loop + MCP 工具调用。
  - 驱动从 DSH --json 事件流重建轨迹（assistant text / tool_call+tool_result 对）。
  - evaluate_simulation 评估官方 reward（db_check + action_checks + nl_assertions，judge override）。

不改 src、不改 frozen；本文件为 Evaluator 拥有的实验驱动。
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import subprocess
import sys
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO, "upstream", "tau2-bench", "src"))
sys.path.insert(0, os.path.join(REPO, "src"))

KARE_HARNESS = os.path.expanduser("~/Projects/my_github/kare_harness")
DSH_HOME = "/tmp/dsh-home-m3"
C0_WORKSPACE = "/tmp/c0-workspace"
NODE = os.path.join(KARE_HARNESS, ".tools", "node24", "bin", "node")
DSH_BIN = os.path.join(KARE_HARNESS, "node_modules", "@deepseek-ai", "dsh", "lib", "bin.js")

MAX_STEPS = 200
MAX_ERRORS = 10
SEED = 20261124
MAX_TOKENS_USER = 1024
GATEWAY = "http://127.0.0.1:8787"

WRITE_TOOLS = {
    "cancel_pending_order", "exchange_delivered_order_items",
    "modify_pending_order_address", "modify_pending_order_items",
    "modify_pending_order_payment", "modify_user_address",
    "return_delivered_order_items",
}


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_agent_prompt() -> str:
    """tau2 LLMAgent 的 SYSTEM_PROMPT（instructions + retail policy）。"""
    from tau2.agent.llm_agent import AGENT_INSTRUCTION, SYSTEM_PROMPT
    from tau2.domains.retail.environment import get_environment
    from tau2.runner.build import agent_domain_policy
    env = get_environment()
    policy = agent_domain_policy(env)
    return SYSTEM_PROMPT.format(agent_instruction=AGENT_INSTRUCTION, domain_policy=policy)


def make_user_simulator(task):
    """与 build_user 相同的 user simulator 构造（retail 无 elicitation complication）。"""
    from tau2.domains.retail.environment import get_environment
    from tau2.user.user_simulator import UserSimulator
    from tau2.runner.build import user_tools_for_task
    env = get_environment()
    tools = user_tools_for_task(env, task)
    return UserSimulator(
        tools=tools,
        instructions=str(task.user_scenario),
        llm="anthropic/zai.glm-5",
        llm_args={"api_base": GATEWAY, "max_tokens": MAX_TOKENS_USER},
    )


def run_dsh(task_text: str, session_id: str | None, timeout_s: int = 600) -> tuple[str | None, list[dict]]:
    """一次 DSH headless 调用 → (新 session_id, 事件列表)。"""
    cmd = [NODE, DSH_BIN, "--profile", "headless", "--json"]
    if session_id:
        cmd += ["--session-id", session_id]
    cmd.append(task_text)
    env = dict(os.environ)
    env["DSH_HOME"] = DSH_HOME  # DSH profile apiKeyEnv 需要 KARE_GATEWAY_KEY（已由 main 注入 os.environ）
    proc = subprocess.run(
        cmd, cwd=C0_WORKSPACE, env=env, capture_output=True, text=True, timeout=timeout_s
    )
    if proc.returncode != 0:
        raise RuntimeError(f"DSH exit={proc.returncode} stderr={proc.stderr[-800:]}")
    events = []
    session_id_out = None
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        events.append(ev)
        if ev.get("type") == "session":
            session_id_out = ev.get("sessionId")
        if ev.get("type") == "error":
            raise RuntimeError(f"DSH error event: {ev}")
    return session_id_out, events


def extract_agent_turn(events: list[dict]) -> dict:
    """从事件流提取：tool_call/tool_result 对（按序）+ 最终文本。"""
    calls: list[dict] = []
    final_text = None
    pending: dict[str, dict] = {}
    for ev in events:
        t = ev.get("type")
        if t == "tool_call":
            pending[ev["callId"]] = {"name": ev["tool"], "input": ev.get("input"), "result": None, "status": None}
        elif t == "tool_result":
            c = pending.get(ev["callId"])
            if c is not None:
                c["result"] = ev.get("result")
                c["status"] = ev.get("status")
        elif t == "text":
            final_text = (final_text or "") + ev.get("text", "")
        elif t == "final":
            if ev.get("text"):
                final_text = ev.get("text")
    calls = [c for cid, c in pending.items()]
    # 按事件出现顺序排（dict 保序）
    return {"calls": calls, "final_text": final_text}


def run_cell(task_id: str, trial: int, out_dir: str, run_id: str,
             max_steps: int = MAX_STEPS, dry_run: bool = False) -> dict:
    """跑一个 (task,trial) cell，返回记录。"""
    from tau2.data_model.message import AssistantMessage, ToolMessage, UserMessage, ToolCall, SystemMessage
    from tau2.data_model.simulation import TerminationReason
    from tau2.environment.environment import Environment
    from tau2.domains.retail.environment import get_environment, get_tasks
    from tau2.user.user_simulator import UserSimulator

    tasks = {str(t.id): t for t in get_tasks()}
    task = tasks[task_id]

    # judge override（评估阶段生效）：GLM-5/1024/low via 网关
    from retail_lab.judge import apply_judge_override
    apply_judge_override(args={"reasoning_effort": "low", "max_tokens": 1024, "api_base": GATEWAY})

    user_sim = make_user_simulator(task)
    agent_prompt = build_agent_prompt()

    # τ² 侧本地 env 实例：仅用于初始 db_sha256 + 评估重放（predicted env）。
    # 真实执行在 bridge 进程的 env（单执行者）；两边从同一上游构造，初始 DB 相同。
    local_env = get_environment()

    # 轨迹
    trajectory = []
    first_msg = AssistantMessage(role="assistant", content="Hi! How can I help you today?", cost=0.0)
    trajectory.append(first_msg)

    session_id = None
    termination = None
    num_errors = 0
    step_count = 0
    records: list[dict] = []  # DSH 侧事件日志
    user_cost_acc = 0.0

    dsh_events_log = []

    # 特征运行时（τ² 侧七模块，B4 等价配置）
    from retail_lab.agents.features import FeatureRuntime, load_feature_config
    fcfg = load_feature_config("B4")
    runtime = FeatureRuntime(fcfg)
    from tau2.domains.retail.environment import get_environment as _ge
    _env4tools = _ge()
    from tau2.environment.tool import as_tool
    tools = [as_tool(t) for t in _env4tools.get_tools()]

    current_incoming = first_msg
    user_state = user_sim.get_init_state()
    agent_msgs_for_prepare: list = []  # prepare 的消息视图（不含 system prompt）

    # 计数：usage（DSH 侧 LLM 每轮 usage 来自 status 事件）
    total_input = 0
    total_output = 0
    total_cache_read = 0
    total_cache_write = 0
    user_input = user_output = user_cache_read = user_cache_write = 0
    cost_usd = 0.0
    dsh_calls = 0

    while termination is None:
        step_count += 1
        if step_count > max_steps:
            termination = TerminationReason.MAX_STEPS.value
            break
        # --- 产 user 消息 ---
        user_msg, user_state = user_sim.generate_next_message(current_incoming, user_state)
        user_msg.validate()
        user_cost_acc += float(getattr(user_msg, "cost", 0.0) or 0.0)
        if UserSimulator.is_stop(user_msg):
            termination = TerminationReason.USER_STOP.value
            trajectory.append(user_msg)
            break
        trajectory.append(user_msg)
        agent_msgs_for_prepare.append(user_msg)

        # --- 特征 prepare（addendum）---
        addendum, ctx = runtime.prepare(
            list(agent_msgs_for_prepare), tools, agent_prompt_domain_policy(), str(task.id)
        )

        # --- DSH 调用 ---
        task_text = build_task_text(agent_prompt, addendum, user_msg.content, first_round=(session_id is None))
        dsh_calls += 1
        session_id, events = run_dsh(task_text, session_id)
        dsh_events_log.extend(events)
        for ev in events:
            if ev.get("type") == "status" and "usage" in ev:
                u = ev["usage"]
                total_input += u.get("inputTokens", 0)
                total_output += u.get("outputTokens", 0)
                total_cache_read += u.get("cacheReadTokens", 0)
                total_cache_write += u.get("cacheWriteTokens", 0)
        turn = extract_agent_turn(events)

        # --- 从事件流重建轨迹 ---
        # 工具调用对 → AssistantMessage(tool_calls) + ToolMessage
        if turn["calls"]:
            # 每个调用一条（tau2 协议：assistant 带 tool_calls，紧跟配对 tool 消息）
            # DSH 的多步调用：按顺序逐对插入 assistant(tool_call) + ToolMessage
            from tau2.data_model.message import ToolCall
            for i, c in enumerate(turn["calls"]):
                name = c["name"]
                if name.startswith("mcp__retail__"):
                    name = name[len("mcp__retail__"):]
                tc = ToolCall(id=f"dsh-{session_id[:8]}-{step_count}-{i}",
                              name=name, arguments=c.get("input") or {}, requestor="assistant")
                amsg = AssistantMessage(role="assistant", content="", tool_calls=[tc], cost=0.0)
                amsg.validate()
                trajectory.append(amsg)
                tmsg = ToolMessage(id=tc.id, role="tool", requestor="assistant",
                                   content=str(c.get("result") if c.get("result") is not None else ""),
                                   error=(c.get("status") == "error"))
                trajectory.append(tmsg)
                # post 特征事件（工具回执进 prepare 下一轮视图）
                agent_msgs_for_prepare.extend([amsg, tmsg])
        final_text = turn["final_text"]
        if final_text is None:
            final_text = ""
        agent_reply = AssistantMessage(role="assistant", content=final_text, cost=0.0)
        agent_reply.validate()
        event_post = runtime.post(ctx, agent_reply)
        trajectory.append(agent_reply)
        agent_msgs_for_prepare.append(agent_reply)
        current_incoming = agent_reply

    # --- 评估 ---
    from tau2.data_model.simulation import SimulationRun, TerminationReason
    from tau2.data_model.semantic_communication import CommunicateScoring
    from tau2.evaluator.evaluator import evaluate_simulation, EvaluationType
    from tau2.orchestrator.modes import CommunicationMode

    end_time = _dt.datetime.now(_dt.timezone.utc).isoformat()
    term_enum = TerminationReason(termination) if termination else TerminationReason.MAX_STEPS
    sim = SimulationRun(
        id=f"{run_id}-{task_id}-{trial}",
        task_id=str(task.id),
        start_time=end_time,
        end_time=end_time,
        duration=0.0,
        termination_reason=term_enum,
        reward_info=None,
        user_cost=0.0,
        agent_cost=0.0,
        messages=trajectory,
        seed=SEED,
        mode=CommunicationMode.HALF_DUPLEX.value,
        speech_environment=None,
        trial=trial,
    )
    try:
        reward_info = evaluate_simulation(
            simulation=sim,
            task=task,
            evaluation_type=EvaluationType.ALL,
            solo_mode=False,
            domain="retail",
            mode=CommunicationMode.HALF_DUPLEX,
            env_kwargs={},
            strict_replay=True,
            communicate_scoring=CommunicateScoring(),
            customer_language=None,
        )
        eval_result = {
            "reward": reward_info.reward,
            "reward_basis": reward_info.reward_basis,
            "info": reward_info.info,
        }
    except Exception as e:  # noqa: BLE001
        eval_result = {"error": f"{type(e).__name__}: {e}"}

    n_tool_calls = sum(1 for m in trajectory if getattr(m, "tool_calls", None))
    usage = {
        "agent": {"input": total_input, "output": total_output,
                  "cache_read": total_cache_read, "cache_write": total_cache_write},
        "user": {"input": user_input, "output": user_output,
                 "cache_read": user_cache_read, "cache_write": user_cache_write},
    }
    return {
        "task_id": str(task.id), "trial": trial,
        "termination": termination,
        "steps": step_count, "dsh_calls": dsh_calls,
        "n_tool_calls": n_tool_calls,
        "usage": usage,
        "user_cost": user_cost_acc,
        "result": eval_result,
        "dsh_events": dsh_events_log,
    }


def agent_prompt_domain_policy():
    from tau2.domains.retail.environment import get_environment
    from tau2.runner.build import agent_domain_policy
    return agent_domain_policy(get_environment())


_NO_CONTEXT_NOTE = (
    "Note: the retail tools' _context routing is handled automatically by the "
    "environment - do NOT include a _context parameter in your tool calls."
)


def build_task_text(agent_prompt: str, addendum: str, user_text: str, first_round: bool) -> str:
    parts = []
    if first_round:
        parts.append(
            "You are the customer service agent in this conversation. Follow your operating instructions below strictly.\n\n"
            + agent_prompt
            + "\n\n" + _NO_CONTEXT_NOTE
        )
    if addendum:
        parts.append(addendum)
    parts.append("[Customer]\n" + user_text)
    return "\n\n".join(parts)


def _ensure_gateway_keys():
    """把网关口令映射到 litellm 的 ANTHROPIC_API_KEY（进程内，不落盘）。"""
    env_file = os.path.expanduser("~/Projects/my_github/kare_harness/.env")
    key = os.environ.get("KARE_GATEWAY_KEY", "").strip()
    if not key:
        with open(env_file) as f:
            for line in f:
                if line.startswith("KARE_GATEWAY_KEY="):
                    key = line.split("=", 1)[1].strip().strip('"')
                    break
    if not key:
        raise SystemExit("KARE_GATEWAY_KEY 未找到（env 或 kare_harness/.env）")
    os.environ["KARE_GATEWAY_KEY"] = key
    os.environ.setdefault("ANTHROPIC_API_KEY", key)


def main():
    _ensure_gateway_keys()
    ap = argparse.ArgumentParser()
    ap.add_argument("--task-ids", nargs="+", required=True)
    ap.add_argument("--trial", type=int, default=0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--smoke", action="store_true", help="只跑第一条的简化 smoke（1 轮 + 1 工具调用检查）")
    args = ap.parse_args()

    os.makedirs(C0_WORKSPACE, exist_ok=True)
    # 工作区 AGENTS.md：注入 retail policy（DSH system prompt 组装会读它）
    with open(os.path.join(C0_WORKSPACE, "AGENTS.md"), "w") as f:
        f.write("# Retail Customer Service Agent\n\n" + build_agent_prompt() + "\n")

    results = []
    for tid in args.task_ids:
        os.environ["RETAIL_MCP_TASK"] = f"{tid}:{args.trial}"
        r = run_cell(tid, args.trial, args.out, args.run_id)
        results.append(r)
    with open(args.out, "w") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    print("done:", args.out)


if __name__ == "__main__":
    main()
