"""M4 P1：三层干预 registry（feature-flag 默认关，env 门沿 G4 模式）。

`RETAIL_INTERVENTION_CONFIG`（JSON 路径）未设 → 零行为、零磁盘工件。
设置时按 `(task_id, step)` 查干预；step 为 agent 生成序号（每次
_generate_next_message +1，与 online_trace 的 step 同源）。

三类（M4_ARCH_PLAN §1.1）：
  context_inject      追加文本到 addendum（注入不改消息史）
  context_replace     只改发给模型的上下文（新建 SystemMessage 副本，state 不动）
  context_delete      只从发给模型的视图删最后一条 system addendum（state 不动）
  tool_result_replace 装饰 env.get_response：只替换返回 agent 的 ToolMessage，
                      DB 不动（wrap_get_response 由驱动/测试在 env 上安装）
  short_circuit       生成侧短路：指定 step 不调模型，返回预置消息
  model_replace      模型替换：generate 调用点换模型配置（{"model": ...}）
                      或确定性剧本（{"response": ...}，假模型替换——
                      P0–P3 零付费；真实模型替换留 P4 付费另立项）

干预记录：trace_v2 correction 类（before/after sha + reason + made_by + 位置），
经 online emitter 落盘（无 emitter 时干预仍生效、只缺在线记录——记录属可
观测层，不属干预语义）。
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Optional

CONTEXT_KINDS = ("context_inject", "context_replace", "context_delete")
TOOL_RESULT_KIND = "tool_result_replace"
SHORT_CIRCUIT_KIND = "short_circuit"
MODEL_REPLACE_KIND = "model_replace"  # 第四类根因验证（V2.1:218/397）
KNOWN_KINDS = (CONTEXT_KINDS + (TOOL_RESULT_KIND, SHORT_CIRCUIT_KIND,
                                MODEL_REPLACE_KIND))


def _sha(text: str) -> str:
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


class InterventionRegistry:
    """从 JSON 配置加载的干预清单；按 (task_id, step) 精确匹配。"""

    def __init__(self, spec: dict):
        self.task_id = str(spec.get("task_id"))
        # 门禁③：trial 入定位键（-1 通配，默认显式）
        self.trial = int(spec.get("trial", -1))
        self.interventions: dict[int, list[dict]] = {}
        for iv in spec.get("interventions") or []:
            kind = iv.get("kind")
            if kind not in KNOWN_KINDS:
                raise ValueError(f"未知干预类型: {kind!r}（允许 {KNOWN_KINDS}）")
            self.interventions.setdefault(int(iv["step"]), []).append(dict(iv))
        self._consumed: set[tuple[str, int, int]] = set()  # once 消费标记

    def for_step(self, task_id, step: int, trial: int = -1) -> list[dict]:
        """定位键四元组之一：(task_id, trial, step)。trial 不符（-1 除外）
        或 once 已消费的条目不返回。"""
        if str(task_id) != self.task_id:
            return []
        if int(trial) != self.trial and self.trial != -1:
            return []
        out = []
        for iv in self.interventions.get(int(step), []):
            if iv.get("once") and (str(self.task_id), self.trial,
                                   int(step)) in self._consumed:
                continue
            out.append(dict(iv))
        return out

    def first(self, task_id, step: int, kind: str) -> Optional[dict]:
        for iv in self.for_step(task_id, step):
            if iv["kind"] == kind:
                return iv
        return None


def load_registry() -> Optional[InterventionRegistry]:
    """flag 门：RETAIL_INTERVENTION_CONFIG 未设 → None（零行为）。"""
    path = os.environ.get("RETAIL_INTERVENTION_CONFIG", "").strip()
    if not path:
        return None
    with open(path, encoding="utf-8") as f:
        spec = json.load(f)
    return InterventionRegistry(spec)


def apply_context_interventions(ivs: list[dict], addendum: str,
                                messages: list) -> tuple[str, list]:
    """上下文三类：作用于 addendum 与「发给模型的 messages 视图」。

    messages 是调用方构造的新列表（messages = state.system_messages +
    state.messages 的产物），本函数只改这份视图；对象替换用新副本，
    绝不改动 state 里的对象。
    """
    if not ivs:
        return addendum, messages
    for iv in ivs:
        kind = iv["kind"]
        if kind == "context_inject":
            addendum = (addendum + "\n" + iv["text"]).strip("\n")
        elif kind == "context_replace":
            if not messages:
                continue
            # 只替换视图最后一条 system addendum（新副本，不动 state 对象）
            last_sys = None
            for i in range(len(messages) - 1, -1, -1):
                if getattr(messages[i], "role", None) == "system":
                    last_sys = i
                    break
            if last_sys is None:
                continue
            m = messages[last_sys]
            cls = type(m)
            messages[last_sys] = cls(role="system", content=iv["text"])
        elif kind == "context_delete":
            for i in range(len(messages) - 1, -1, -1):
                if getattr(messages[i], "role", None) == "system":
                    del messages[i]
                    break
    return addendum, messages


def wrap_get_response(env: Any, registry: InterventionRegistry,
                      task_id, on_record=None):
    """工具结果干预：装饰 env.get_response（in-process，不改上游文件）。

    只替换返回 agent 的 ToolMessage content；DB 的真实状态由原
    get_response 执行、不受影响（替换不改 DB 断言见测试）。
    step 由 call 序号近似（每次 get_response 即一次工具执行，与生成
    step 解耦——干预键用 call_id 精确匹配）。
    """
    original = env.get_response

    def get_response(tool_call):
        result = original(tool_call)
        iv = _match_tool_result(registry, task_id, tool_call)
        if iv is not None:
            before = _sha(result.content or "")
            result.content = str(iv["content"])
            after = _sha(result.content)
            if on_record is not None:
                on_record({
                    "kind": TOOL_RESULT_KIND, "call_id": _call_id(tool_call),
                    # 门禁③：定位四元组
                    "task_id": registry.task_id, "trial": registry.trial,
                    "step": int(iv.get("step", -1)),
                    "before_sha256": before, "after_sha256": after,
                    "reason": "intervention:tool_result_replace",
                    "made_by": "intervention_registry",
                })
        return result

    env.get_response = get_response
    return env


def _call_id(tool_call) -> str:
    return str(getattr(tool_call, "id", "") or "")


def _match_tool_result(registry: InterventionRegistry, task_id,
                       tool_call) -> Optional[dict]:
    """门禁③收紧：通配 "*" 须显式 opt-in 且带 once:true 一次性消费
    （首次匹配即失效并记 _consumed），防误伤非目标调用；默认精配。"""
    cid = _call_id(tool_call)
    for step, ivs in sorted(registry.interventions.items()):
        for iv in ivs:
            if iv["kind"] != TOOL_RESULT_KIND:
                continue
            key = str(iv.get("call_id"))
            if key == "*" and not iv.get("once"):
                raise ValueError(
                    'call_id:"*" 通配须显式声明 once:true（一次性消费，'
                    "防影响非目标调用）")
            if key == "*" or key == cid:
                if iv.get("once"):
                    mark = (str(registry.task_id), registry.trial, int(step))
                    if mark in registry._consumed:
                        continue  # 已消费：不再是候选
                    registry._consumed.add(mark)
                return iv
    return None
