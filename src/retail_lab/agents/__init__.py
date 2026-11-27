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
        if isinstance(message, MultiToolMessage):
            state.messages.extend(message.tool_messages)
        else:
            state.messages.append(message)

        addendum, ctx = self.feature_runtime.prepare(
            state.messages, self.tools, self.domain_policy, self.task_id
        )
        messages = state.system_messages + state.messages
        if addendum:
            # 关键：增强提示放在消息末尾的临时 SystemMessage，不改 system_messages[0]。
            # 这样 system + 历史对话的前缀逐轮稳定，prompt prefix cache 才能命中；
            # 该消息不写回 state.messages，下一轮不会重复累积。
            messages = messages + [
                SystemMessage(role="system", content=addendum)
            ]
        tools = self.feature_runtime.select_tools(self.tools, ctx)

        assistant_message = generate(
            model=self.llm,
            tools=tools,
            messages=messages,
            call_name="agent_response",
            **self.llm_args,
        )
        event = self.feature_runtime.post(ctx, assistant_message)
        raw_data = dict(getattr(assistant_message, "raw_data", None) or {})
        raw_data["retail_lab_features"] = event
        assistant_message.raw_data = raw_data
        return assistant_message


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
