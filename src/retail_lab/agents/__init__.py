"""自定义 Agent 注册入口（M0-3b）。

**必须**在 `tau2.cli` 构建 argparse 之前完成注册：`src/tau2/cli.py:79-83` 的
`--agent` 用 `choices=get_options().agents`，choices 在 parser 构造那一刻求值，
晚注册就会 `invalid choice`。`scripts/run_tau2.py` 就是为此而存在的唯一入口。

工厂签名固定为 `factory(tools, domain_policy, **kwargs)`：上游
`src/tau2/runner/build.py:166` 以关键字 `tools` / `domain_policy` / `llm` /
`llm_args` / `task` / `audio_native_config` / `audio_taps_dir` 调用。
"""

from tau2.agent.llm_agent import LLMAgent
from tau2.registry import registry

#: B 组（Enhanced）在 `--agent` 里的名字。
ENHANCED_AGENT_NAME = "enhanced"


class EnhancedLLMAgent(LLMAgent):
    """B 组 Agent 骨架。

    当前与原生 `LLMAgent`（`src/tau2/agent/llm_agent.py:54`）行为完全一致，
    只提供名字与接入点；算法增强（memory / retrieval / skills 等）按 M2 计划
    在子类里实现，不改上游代码。
    """

    variant = ENHANCED_AGENT_NAME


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
