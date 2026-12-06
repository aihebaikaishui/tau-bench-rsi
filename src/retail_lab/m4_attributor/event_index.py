"""确定性事件索引（计划 §3.2：首错按预定义事件 ID 对齐）。

事件 ID 规则（预定义，跨轨迹稳定）：
  msg:<run>:<task>:<trial>:<turn>            v1 消息（role/turn_idx 定位）
  tool-call:<task>:<trial>:<cid>             工具调用（call_id）
  tool-result:<task>:<trial>:<cid>           工具回执
  state:<task>:<trial>:step-<n>              v2 逐 step db 锚
  mc:<task>:<trial>:<call_id>                v2 model_call
edges：输入→输出因果链（逆向追溯用）。
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Event:
    event_id: str
    kind: str          # message | tool_call | tool_result | state_anchor | model_call
    turn: int | None = None
    role: str | None = None
    call_id: str | None = None
    refs: list[str] = field(default_factory=list)   # 指向关联事件 ID
    payload: dict = field(default_factory=dict)


class EventIndex:
    def __init__(self, task_id: str, trial: int):
        self.task_id = str(task_id)
        self.trial = int(trial)
        self.events: list[Event] = []
        self._by_id: dict[str, Event] = {}

    def _add(self, e: Event) -> Event:
        if e.event_id in self._by_id:
            raise ValueError(f"事件 ID 撞键: {e.event_id}")
        self.events.append(e)
        self._by_id[e.event_id] = e
        return e

    def build_from_v1(self, v1_messages: list[dict]) -> "EventIndex":
        """从 v1 message 记录构建（核心链路；v2 可选补充）。"""
        prev_tool_results: list[str] = []
        for m in v1_messages:
            turn = m.get("turn_idx")
            eid = f"msg:{self.task_id}:{self.trial}:{turn}"
            e = self._add(Event(eid, "message", turn=turn, role=m.get("role"),
                                payload={"content": (m.get("content") or "")[:400],
                                         "tool_error": bool(m.get("tool_error"))}))
            e.refs.extend(prev_tool_results)
            prev_tool_results = []
            if m.get("role") == "assistant":
                for c in m.get("tool_calls") or []:
                    cid = str(c.get("id"))
                    tc = self._add(Event(
                        f"tool-call:{self.task_id}:{self.trial}:{cid}",
                        "tool_call", turn=turn, call_id=cid,
                        payload={"name": c.get("name"),
                                 "arguments": c.get("arguments")}))
                    tc.refs.append(eid)
            elif m.get("role") == "tool":
                rid = f"tool-result:{self.task_id}:{self.trial}:{m.get('tool_call_id')}"
                tr = self._add(Event(rid, "tool_result", turn=turn,
                                     call_id=str(m.get("tool_call_id")),
                                     payload={"error": bool(m.get("tool_error")),
                                              "content": (m.get("content") or "")[:400]}))
                prev_tool_results.append(rid)
                # 因果链：tool-result → tool-call（回执由调用产生）
                tr.refs.append(
                    f"tool-call:{self.task_id}:{self.trial}:{m.get('tool_call_id')}")
        return self

    def add_state_anchor(self, step: int, db_sha: str) -> Event:
        return self._add(Event(f"state:{self.task_id}:{self.trial}:step-{step}",
                               "state_anchor", turn=step,
                               payload={"db_sha256": db_sha}))

    def get(self, event_id: str) -> Event | None:
        return self._by_id.get(event_id)

    def before(self, event_id: str) -> list[Event]:
        """逆向追溯：顺序上在该事件之前的全部事件（含因果引用）。"""
        idx = next(i for i, e in enumerate(self.events) if e.event_id == event_id)
        return self.events[:idx]

    def trace_back(self, event_id: str, depth: int = 8) -> list[str]:
        """沿 refs 逆向追溯因果链（限深防环）。"""
        chain, stack, seen = [], [event_id], set()
        while stack and len(chain) < depth:
            cur = stack.pop(0)
            if cur in seen:
                continue
            seen.add(cur)
            chain.append(cur)
            e = self._by_id.get(cur)
            if e:
                stack.extend(e.refs)
        return chain
