"""自定义 Agent 注册入口（M0-3b / M2-1）。

**必须**在 `tau2.cli` 构建 argparse 之前完成注册：`src/tau2/cli.py:79-83` 的
`--agent` 用 `choices=get_options().agents`，choices 在 parser 构造那一刻求值，
晚注册就会 `invalid choice`。`scripts/run_tau2.py` 与 `scripts/run_trace.py`
两个入口都必须在构建 orchestrator 之前调用 `register_all()`。

工厂签名固定为 `factory(tools, domain_policy, **kwargs)`：上游
`src/tau2/runner/build.py:166` 以关键字 `tools` / `domain_policy` / `llm` /
`llm_args` / `task` / `audio_native_config` / `audio_taps_dir` 调用。
"""

from __future__ import annotations

import json
from typing import Optional

from tau2.agent.llm_agent import LLMAgent
from tau2.data_model.message import (
    AssistantMessage,
    MultiToolMessage,
    SystemMessage,
    UserMessage,
)
from tau2.registry import registry
from tau2.utils.llm_utils import generate

from retail_lab.agents.features import (
    FeatureConfig,
    FeatureRuntime,
    feature_config_from_env,
)

#: B 组（Enhanced）在 `--agent` 里的名字。
ENHANCED_AGENT_NAME = "enhanced"


class EnhancedLLMAgent(LLMAgent):
    """B 组 Agent：原生 LLMAgent + 7 个可开关模块（M2-1 骨架）。

    B0（模块全关）时模型输入与 `LLMAgent` 完全一致：唯一区别是 assistant
    消息的 `raw_data` 里多一个 `retail_lab_features` 字段，不改内容、工具集或
    生成参数。模块只消费对话、工具回执、domain policy 与配置，不读取 task
    金标、reward 或 Test/Holdout 产物。
    """

    variant = ENHANCED_AGENT_NAME

    def __init__(
        self,
        tools,
        domain_policy,
        llm,
        llm_args=None,
        additional_stop_tool_names=frozenset(),
        feature_config: Optional[FeatureConfig] = None,
        task=None,
    ):
        super().__init__(
            tools=tools,
            domain_policy=domain_policy,
            llm=llm,
            llm_args=llm_args,
            additional_stop_tool_names=additional_stop_tool_names,
        )
        self.task_id = getattr(task, "id", None)
        self.feature_config = feature_config or feature_config_from_env()
        self.feature_runtime = FeatureRuntime(self.feature_config)

    def _generate_next_message(self, message, state) -> AssistantMessage:
        if isinstance(message, UserMessage) and message.is_audio:
            raise ValueError("User message cannot be audio. Use VoiceLLMAgent instead.")
        incoming = (
            list(message.tool_messages)
            if isinstance(message, MultiToolMessage)
            else [message]
        )
        # M4 P0/P1：在线 trace（RETAIL_TRACE_V2_OUT）与三层干预
        # （RETAIL_INTERVENTION_CONFIG），均 env 门、默认关零行为。
        from retail_lab.agents.online_trace import get_emitter  # noqa: PLC0415
        from retail_lab.agents.interventions import (  # noqa: PLC0415
            apply_context_interventions, load_registry)

        emitter = getattr(self, "_v2_emitter", None)
        if emitter is None and not hasattr(self, "_v2_emitter_checked"):
            emitter = get_emitter(self.task_id)
            self._v2_emitter = emitter
            self._v2_emitter_checked = True
        registry = getattr(self, "_iv_registry", None)
        if registry is None and not hasattr(self, "_iv_registry_checked"):
            registry = load_registry()
            self._iv_registry = registry
            self._iv_registry_checked = True
        self._iv_step = getattr(self, "_iv_step", 0) + 1
        step = self._iv_step
        step_ivs = registry.for_step(self.task_id, step) if registry else []
        if emitter is not None and not getattr(emitter, "_ctx_done", False):
            emitter.emit_context(state.system_messages, incoming)
            emitter._ctx_done = True
        if emitter is not None:
            emitter.emit_tool_results(incoming)
        addendum, ctx = self.feature_runtime.prepare(
            state.messages + incoming,
            self.tools,
            self.domain_policy,
            self.task_id,
        )
        # P1 上下文干预（inject）：在 addendum 持久化之前作用（注入经
        # addendum 通道进入消息史——I1 同构）；replace/delete 只改模型视图。
        inject_ivs = [iv for iv in step_ivs if iv["kind"] == "context_inject"]
        view_ivs = [iv for iv in step_ivs
                    if iv["kind"] in ("context_replace", "context_delete")]
        if inject_ivs:
            addendum, _ = apply_context_interventions(inject_ivs, addendum, [])
        # 关键：addendum 持久化在 agent state 里，且放在本轮 incoming 之前。
        # 消息列表只追加：state.messages 逐轮变成
        # [D1, user1, assistant1, D2, tool, ...]，下一轮 prompt 以上一轮完整
        # prompt 为前缀，provider prefix cache 才能随轮增长；最后一条仍是
        # 本轮的 user/tool，不是 system。
        if addendum:
            state.messages.append(SystemMessage(role="system", content=addendum))
        if isinstance(message, MultiToolMessage):
            state.messages.extend(message.tool_messages)
        else:
            state.messages.append(message)

        messages = state.system_messages + state.messages
        # P1 上下文干预（replace/delete）：只改发给模型的视图（新副本/仅删
        # 视图项），state 不动
        if view_ivs:
            _, messages = apply_context_interventions(view_ivs, addendum, messages)
        tools = self.feature_runtime.select_tools(self.tools, ctx)

        # P1 执行流程干预（生成侧短路一期）：指定 step 不调模型，返回预置
        # 消息；prepare/post 照常（features 事件结构保持 B4 同形）。
        short = next((iv for iv in step_ivs
                      if iv["kind"] == "short_circuit"), None)
        rep = next((iv for iv in step_ivs
                    if iv["kind"] == "model_replace"), None)
        if short is not None:
            from tau2.data_model.message import AssistantMessage as _AM  # noqa: PLC0415

            assistant_message = _AM(role="assistant",
                                    content=str(short["content"]), cost=0.0)
            assistant_message.validate()
        elif rep is not None:
            # 模型替换（第四类根因验证）：换生成器；剧本替换零付费
            if "response" in rep:
                from tau2.data_model.message import AssistantMessage as _AM2  # noqa: PLC0415
                assistant_message = _AM2(role="assistant",
                                        content=str(rep["response"]), cost=0.0)
                assistant_message.validate()
            else:
                assistant_message = generate(
                    model=str(rep.get("model", self.llm)),
                    tools=tools, messages=messages,
                    call_name="agent_response", **self.llm_args)
        else:
            assistant_message = generate(
                model=self.llm,
                tools=tools,
                messages=messages,
                call_name="agent_response",
                **self.llm_args,
            )
        # 门禁②：先取模型原始输出全量（guard post 会原地裁剪 tool_calls）
        _all_calls = list(getattr(assistant_message, "tool_calls", None) or [])
        all_ids_snapshot = [str(c.id) for c in _all_calls]
        # 再算 Policy Guard 决策（post），保证 model_call 能带三分关联键
        event = self.feature_runtime.post(ctx, assistant_message)
        raw_data = dict(getattr(assistant_message, "raw_data", None) or {})
        raw_data["retail_lab_features"] = event
        if step_ivs:  # 仅干预发生时才写标记：flag 关/无干预时 raw_data 与 B4 逐字节同构
            raw_data["retail_lab_intervention"] = {
                "step": step,
                "kinds": [iv["kind"] for iv in step_ivs],
            }
        assistant_message.raw_data = raw_data
        # -- 在线 v2 产出（三分关联键，门禁②） -------------------------
        if emitter is not None:
            pg = (event or {}).get("policy_guard") or {}
            # guard 事件无 kept_call_ids（features.py:714-721 原地裁剪）——
            # kept = post 之后残留的调用；all = post 之前快照
            kept = {str(c.id) for c in
                    (getattr(assistant_message, "tool_calls", None) or [])}
            all_ids = all_ids_snapshot
            pg_ref = f"features:{_after_sha(json.dumps(event, sort_keys=True, ensure_ascii=False, default=str))[:16]}" if event else None
            mc_rec = emitter.emit_model_call(
                assistant_message,
                (str(rep["model"]) if rep is not None and rep.get("model")
                 else (f"scripted://{_after_sha(str(rep.get('response', '')))[:16]}"
                       if rep is not None else self.llm)),
                messages, step=step,
                policy_guard_ref=pg_ref, all_call_ids=all_ids,
                kept_call_ids=sorted(kept))
            emitter.emit_tool_calls(assistant_message, step=step,
                                    kept_ids=kept or None,
                                    all_calls=_all_calls)
            emitter.emit_db_anchor(self.tools, step=step)
            if short is not None:
                emitter.emit_correction({
                    "kind": "short_circuit", "step": step,
                    "before_sha256": None,  # 未调模型，无原响应可哈希
                    "after_sha256": _after_sha(str(short["content"])),
                    "reason": "intervention:short_circuit",
                    "made_by": "intervention_registry",
                })
            if rep is not None:
                emitter.emit_correction({
                    "kind": "model_replace", "step": step,
                    "before_sha256": None,  # 原模型输出未产生（已替换）
                    "after_sha256": _after_sha(str(rep.get(
                        "response", getattr(assistant_message, "content", "")
                        or ""))),
                    "reason": "intervention:model_replace",
                    "made_by": "model_replacement",
                    "model_call_ref": mc_rec.get("record_sha256")
                    if mc_rec else None,
                })
        return assistant_message


def _after_sha(text: str) -> str:
    import hashlib  # noqa: PLC0415

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def create_enhanced_agent(tools, domain_policy, **kwargs):
    """注册到 `tau2.registry` 的工厂（注册名见 `ENHANCED_AGENT_NAME`）。"""
    llm = kwargs.get("llm")
    if not llm:
        raise ValueError(
            "create_enhanced_agent 需要 llm（上游 build_agent 总会传；"
            "手工调用时请显式给 --agent-llm）"
        )
    return EnhancedLLMAgent(
        tools=tools,
        domain_policy=domain_policy,
        llm=llm,
        llm_args=kwargs.get("llm_args"),
        additional_stop_tool_names=kwargs.get("additional_stop_tool_names") or frozenset(),
        feature_config=kwargs.get("feature_config"),
        task=kwargs.get("task"),
    )


def register_all() -> list[str]:
    """注册本项目全部自定义 Agent，返回本次新增注册的名字。

    幂等：上游 `registry.register_agent_factory` 对同名重复注册会
    `raise ValueError`（`src/tau2/registry.py:112` 起），故先查后注册。
    """
    registered: list[str] = []
    if registry.get_agent_factory(ENHANCED_AGENT_NAME) is None:
        registry.register_agent_factory(create_enhanced_agent, ENHANCED_AGENT_NAME)
        registered.append(ENHANCED_AGENT_NAME)
    return registered
