"""M4 P2/P3：checkpoint 真实状态恢复 + sim runner + fork。

设计（M4_ARCH_PLAN §1.2，复核 75 判「DB dump 载体正确且必要」）：
- 恢复四要素的载体：Agent 消息史（pydantic model_dump 逐条，重建
  LLMAgentState）、UserSim 状态（pydantic model_dump；非 pydantic 对象
  按可 JSON 序列化值**原样存**，跨进程一致性由调用方保证）、Env/DB
  （**完整 DB dump 为恢复载体**，db_sha256
  只做先校验后载入，不符 fail-closed 拒载）、执行位置（step 索引 +
  turn 游标）。
- marker：`ckpt_pending`（可续跑）/ `ckpt_complete`（拒续跑，防重复计费）
  ——复核 73 M73-2 命名。
- replay 与 checkpoint 依赖顺序：ck=O(1) 快照、replay=O(k) 推导；恢复
  =最近 ck 起步；replay 重放结果与 ck sha 对账互为校验。
- flag：RETAIL_CHECKPOINT_DIR 未设时 CheckpointStore.disabled()，
  零行为零磁盘；本模块只增不改——不触碰上游 orchestrator。
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

from retail_lab.db_canon import db_canonical_sha256
from retail_lab.trace_v2 import _history_sha


class CheckpointError(Exception):
    """checkpoint fail-closed（sha 不符/marker 状态非法/恢复对象损坏）。"""


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + f".tmp.{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


class CheckpointStore:
    """per-(task,trial) checkpoint 目录。flag 门由入口函数控制。"""

    def __init__(self, root: Path, task_id: str, trial: int = 0):
        self.dir = Path(root) / f"task-{task_id}-trial-{int(trial)}"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.task_id = str(task_id)
        self.trial = int(trial)

    # -- marker ---------------------------------------------------------
    def _marker_path(self) -> Path:
        return self.dir / "marker.json"

    def set_phase(self, phase: str) -> None:
        if phase not in ("ckpt_pending", "ckpt_complete"):
            raise CheckpointError(f"非法 marker phase: {phase!r}")
        _atomic_write(self._marker_path(), json.dumps(
            {"phase": phase, "task_id": self.task_id, "trial": self.trial}))

    def phase(self) -> Optional[str]:
        p = self._marker_path()
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))["phase"]
        except Exception as e:  # noqa: BLE001
            raise CheckpointError(f"marker 损坏: {type(e).__name__}: {e}") from e

    # -- 保存/恢复 -------------------------------------------------------
    def save(self, step: int, agent_state: Any, user_state: Any,
             env: Any, cursor: str, incoming: Any = None,
             config_sha: str | None = None) -> dict:
        """step 后落 ck：消息史/用户态/DB dump/游标（四要素载体全量）。"""
        db_dump = env.tools.db.model_dump()
        db_sha = db_canonical_sha256(db_dump)
        user_dump = user_state
        if user_state is not None and hasattr(user_state, "model_dump"):
            user_dump = user_state.model_dump()
        payload = {
            "schema": "m4-ckpt-v1", "step": int(step), "cursor": cursor,
            "task_id": self.task_id, "trial": self.trial,
            "system_messages": [m.model_dump() for m in agent_state.system_messages],
            "messages": [m.model_dump() for m in agent_state.messages],
            "user_state": user_dump,
            "incoming": (incoming.model_dump()
                         if getattr(incoming, "model_dump", None) is not None
                         and incoming is not None else None),
            "config_sha256": config_sha,  # 门禁④：配置一致性校验锚
            "db": db_dump, "db_sha256": db_sha,
            "history_sha256": _history_sha(
                [{"role": m.get("role"), "content": m.get("content")}
                 for m in [x.model_dump() for x in agent_state.messages]],
                len(agent_state.messages)),
        }
        _atomic_write(self.dir / f"ck-{int(step)}.json",
                      json.dumps(payload, ensure_ascii=False))
        self.set_phase("ckpt_pending")
        return payload

    def complete(self) -> None:
        self.set_phase("ckpt_complete")

    def latest(self) -> Optional[dict]:
        cks = sorted(self.dir.glob("ck-*.json"),
                     key=lambda p: int(p.stem.split("-")[1]))
        return json.loads(cks[-1].read_text(encoding="utf-8")) if cks else None

    def load_at(self, step: int) -> dict:
        p = self.dir / f"ck-{int(step)}.json"
        if not p.exists():
            raise CheckpointError(f"ck-{step} 不存在")
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            raise CheckpointError(
                f"ck-{step} 损坏 fail-closed: {type(e).__name__}: {e}") from e

    def verify_fileset(self) -> None:
        """门禁④：marker 与 ck 文件集一致性。"""
        phase = self.phase()
        cks = list(self.dir.glob("ck-*.json"))
        if phase == "ckpt_complete" and not cks:
            raise CheckpointError(
                "marker=ckpt_complete 但无任何 ck 文件（文件集不一致）")

    def restore(self, step: Optional[int] = None,
                readonly: bool = False,
                expect_config_sha: Optional[str] = None,
                allow_config_override: bool = False) -> dict:
        """恢复四要素（fail-closed）。

        resume 通道（readonly=False）：marker=ckpt_complete 拒续跑（防
        重复计费）。fork 只读通道（readonly=True，M78-A1 修复）：允许从
        complete 的 ck 载入做分析分叉，但调用方不得写回主线 ck/marker。
        """
        phase = self.phase()
        if phase == "ckpt_complete" and not readonly:
            raise CheckpointError(
                "marker=ckpt_complete：拒绝续跑（防重复计费），须重新开始；"
                "只读分析分叉请走 restore(readonly=True)")
        self.verify_fileset()  # 门禁④：先文件集一致性（complete+零 ck 即拒）
        ck = self.load_at(step) if step is not None else self.latest()
        if ck is None:
            raise CheckpointError("无可用 checkpoint")
        # sha 先校验后载入，不符 fail-closed
        actual = db_canonical_sha256(ck["db"])
        if actual != ck["db_sha256"]:
            raise CheckpointError(
                f"ck-{ck['step']} db_sha256 不符：记录 {ck['db_sha256'][:12]}… "
                f"!= 实际 {actual[:12]}…，拒绝载入")
        # 门禁④：配置一致性（model/feature 配置 sha；模型替换实验走显式
        # override 并在返回值记标记——隐性漂移一律 fail-closed）
        config_override = False
        if (expect_config_sha is not None
                and ck.get("config_sha256")
                and expect_config_sha != ck["config_sha256"]):
            if not allow_config_override:
                raise CheckpointError(
                    f"config_sha256 不符：ck {ck['config_sha256'][:12]}… != "
                    f"期望 {expect_config_sha[:12]}…；模型替换实验请显式 "
                    "allow_config_override=True")
            config_override = True
        incoming = None
        if ck.get("incoming"):
            d = ck["incoming"]
            if isinstance(d, dict) and d.get("tool_messages"):
                from tau2.data_model.message import MultiToolMessage  # noqa: PLC0415
                incoming = MultiToolMessage.model_validate(d)
            elif isinstance(d, dict) and d.get("role"):
                incoming = _role_class(d["role"]).model_validate(d)
        # 门禁④：恢复后 invariants
        _assert_invariants(ck, ck.get("incoming"))
        return {
            "agent_state": _rebuild_agent_state(ck),
            "user_state": ck["user_state"],
            "env": _rebuild_env(ck["db"]),
            "step": int(ck["step"]),
            "cursor": ck["cursor"],
            "incoming": incoming,
            "config_override": config_override,
            "ck": ck,
        }


def _assert_invariants(ck: dict, incoming: Any) -> None:
    """门禁④：恢复后 invariants（fail-closed）。"""
    valid = {"system", "user", "assistant", "tool"}
    roles = [m.get("role") for m in ck["messages"]]
    bad = [r for r in roles if r not in valid]
    if bad:
        raise CheckpointError(f"消息角色非法（invariant）：{bad[:3]}")
    # incoming 为 tool 结果 ⇒ 消息史末条 assistant 必带 tool_calls
    if isinstance(incoming, dict) and incoming.get("role") == "tool":
        last_assistant = next((m for m in reversed(ck["messages"])
                               if m.get("role") == "assistant"), None)
        if not (last_assistant and last_assistant.get("tool_calls")):
            raise CheckpointError(
                "invariant 不符：incoming 是 tool 结果但消息史无对应 "
                "assistant tool_calls")


def _role_class(role: str):
    from tau2.data_model.message import (  # noqa: PLC0415
        AssistantMessage, SystemMessage, ToolMessage, UserMessage)

    return {"system": SystemMessage, "user": UserMessage,
            "assistant": AssistantMessage, "tool": ToolMessage}[role]


def _rebuild_agent_state(ck: dict) -> Any:
    """四要素 1：消息序列重建 LLMAgentState（逐条 model_validate）。"""
    from tau2.agent.llm_agent import LLMAgentState  # noqa: PLC0415

    state = LLMAgentState(system_messages=[], messages=[])
    state.system_messages = [
        _role_class("system").model_validate(d) for d in ck["system_messages"]]
    state.messages = [
        _role_class(d.get("role")).model_validate(d) for d in ck["messages"]]
    return state


def _rebuild_env(db_dump: dict) -> Any:
    """四要素 3：完整 DB dump 为恢复载体（sha 已校验后才进这里）。"""
    from tau2.domains.retail.data_model import RetailDB  # noqa: PLC0415
    from tau2.domains.retail.environment import get_environment  # noqa: PLC0415

    return get_environment(db=RetailDB.model_validate(db_dump))


def replay_db_to_step(tool_calls_log: list[dict],
                      expect_sha: str) -> str:
    """replay 原语：从 initial DB 重放记录的工具调用，返回 db sha。

    与 ck sha 对账互为校验（M4_ARCH_PLAN §1.2 依赖顺序 ④）。
    tool_calls_log: [{"name":…, "arguments":…}]（与真实执行同序）。
    """
    from tau2.domains.retail.environment import get_environment  # noqa: PLC0415
    from tau2.data_model.message import ToolCall  # noqa: PLC0415

    env = get_environment()
    for i, c in enumerate(tool_calls_log):
        tc = ToolCall(id=f"replay-{i}", name=c["name"],
                      arguments=c["arguments"], requestor="assistant")
        env.get_response(tc)
    sha = db_canonical_sha256(env.tools.db.model_dump())
    if expect_sha is not None and sha != expect_sha:
        raise CheckpointError(
            f"replay 对账失败：ck {expect_sha[:12]}… != replay {sha[:12]}…")
    return sha


class FakeUserSim:
    """P2/P3 假用户（零付费）：剧本消息 + 计数状态（可序列化）。"""

    def __init__(self, script: list[str]):
        self.script = list(script)

    def get_init_state(self):
        return {"n": 0}

    def set_seed(self, seed: int) -> None:
        pass  # 剧本确定性，无需种子（上游接口要求存在）

    def generate_next_message(self, incoming, state):
        from tau2.data_model.message import UserMessage  # noqa: PLC0415

        n = int(state["n"]) if state else 0
        state = {"n": n + 1}
        content = self.script[n] if n < len(self.script) else "###STOP###"
        msg = UserMessage(role="user", content=content)
        msg.validate()
        return msg, state


def run_sim(agent, user_sim, env, max_steps: int,
            ck: Optional[CheckpointStore] = None,
            restored: Optional[dict] = None,
            exit_after: Optional[int] = None,
            budget: Optional[Any] = None,
            call_estimate_usd: float = 0.0) -> dict:
    """最小 sim runner（不触碰上游 orchestrator；仅用于 P2/P3 测试与驱动）。

    restored 传入时从 checkpoint 续跑（恢复=ck 起步），否则 fresh 开始。
    exit_after=k：写完 step k 的 ck 后 os._exit(3)（崩溃注入——确定性替代
    kill-9，无计时抖动，跳过一切清理）。
    budget（M80-A1）：每次 agent 生成步**之前**过预算闸（与主循环共用
    同一 BudgetLedger，跨路径累计）；拒发即抛 BudgetExceeded，零调用。
    """
    import os as _os  # noqa: PLC0415

    if restored is not None:
        agent_state = restored["agent_state"]
        user_state = restored["user_state"]
        env = restored["env"]
        step = restored["step"]
        incoming = restored.get("incoming")
    else:
        agent_state = agent.get_init_state()
        user_state = user_sim.get_init_state()
        step = 0
        incoming = None
    tool_log = list(restored.get("tool_log", [])) if restored else []
    termination = None
    while step < max_steps:
        pending_tool = (
            incoming is not None
            and (getattr(incoming, "tool_messages", None) is not None
                 or getattr(incoming, "role", "") == "tool"))
        if not pending_tool:
            from tau2.user.user_simulator import UserSimulator  # noqa: PLC0415

            user_msg, user_state = user_sim.generate_next_message(
                incoming, user_state)
            if UserSimulator.is_stop(user_msg):
                termination = "user_stop"
                break
            incoming = user_msg
        if budget is not None:
            from retail_lab.budget import BudgetLedger  # noqa: PLC0415
            budget.check_budget(call_estimate_usd)  # 生成步前过闸（M80-A1）
        assistant, agent_state = agent.generate_next_message(incoming,
                                                             agent_state)
        step += 1
        if getattr(assistant, "tool_calls", None):
            results = [env.get_response(tc)
                       for tc in assistant.tool_calls]
            for tc in assistant.tool_calls:
                tool_log.append({"name": tc.name, "arguments": tc.arguments})
            if len(results) > 1:
                from tau2.data_model.message import MultiToolMessage  # noqa: PLC0415
                incoming = MultiToolMessage(role="tool",
                                           tool_messages=results)
            else:
                incoming = results[0]
        else:
            incoming = assistant
        if ck is not None:
            ck.save(step, agent_state, user_state, env,
                    cursor="after_agent_step", incoming=incoming)
            if exit_after is not None and step >= exit_after:
                _os._exit(3)  # 崩溃注入：跳过一切清理（kill-9 语义）
    if termination is None:
        termination = "max_steps"
    if ck is not None:
        ck.complete()
    return {"state": agent_state, "termination": termination, "step": step,
            "tool_log": tool_log,
            "db_sha256": db_canonical_sha256(env.tools.db.model_dump())}


def fork_run(ckpt_dir: Path, task_id: str, trial: int, at_step: int,
             agent_factory, user_sim, max_steps: int,
             registry=None, budget: Optional[Any] = None,
             call_estimate_usd: float = 0.0) -> dict:
    """P3 fork：从 ck at_step 恢复（四要素）→ 应用干预 → 续跑分叉。

    主线 ck 目录与对象全程只读（隔离断言见测试）；干预经 agent 侧
    registry（P1 机制）在恢复后的续跑中生效。
    """
    # M78-A1：fork 走只读恢复通道——允许从 ckpt_complete 的主线分叉
    # （M4 失败 case=终局轨迹分叉的日常路径）；主线 ck/marker 全程零写。
    store = CheckpointStore(Path(ckpt_dir), task_id, trial)
    restored = store.restore(at_step, readonly=True)
    agent = agent_factory()
    env = restored["env"]
    tool_records: list[dict] = []
    if registry is not None:
        agent._iv_registry = registry
        agent._iv_registry_checked = True
        # step 对齐：恢复点之后的第一个生成步 = at_step + 1
        agent._iv_step = at_step
        # FINDING-1 修复：registry 含 tool_result_replace 时装 P1 的
        # env 包装（受控替换进 fork 轨迹；DB 仍不动）
        if any(iv["kind"] == "tool_result_replace"
               for ivs in registry.interventions.values() for iv in ivs):
            from retail_lab.agents.interventions import wrap_get_response  # noqa: PLC0415

            env = wrap_get_response(env, registry, task_id,
                                    on_record=tool_records.append)
    # 从恢复状态续跑（不传 ck——分叉与主线隔离，零写回）；budget 与
    # 主线共用同一台账（M80-A1：fork 调用同过闸，跨路径累计）
    result = run_sim(agent, user_sim, env, max_steps,
                     restored={**restored, "env": env, "tool_log": []},
                     budget=budget, call_estimate_usd=call_estimate_usd)
    result["fork_at_step"] = at_step
    result["fork_history_sha256"] = restored["ck"]["history_sha256"]
    result["fork_input_sha256"] = restored["ck"]["history_sha256"]  # §5.2 配方
    result["fork_readonly"] = True          # M78-A1：只读通道标记
    result["fork_run_id"] = f"fork-{task_id}-{trial}-at{at_step}"
    result["fork_tool_replace_records"] = tool_records
    return result
