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


# ===== M4-2 收口（2026-12-07）：金标 evidence_id 空间适配 =====

def build_from_package(evidence: list[dict]) -> "EventIndex":
    """从金标案例包构造事件索引（Chief m4-m2-attributor-finalize-v1 第 3 项）。

    金标 first_error 用**包证据 ID**（ev-N-role，如 "ev-21-assistant"）——
    本构造器把包 evidence 的 evidence_id 作为事件 ID，使归因器的
    first_error_candidates 直接落在金标 ID 空间（Top-1/Top-3 可对齐）。
    因果链：tool-result → 同 tool_call_id 的调用事件；assistant → 前序
    tool-result（回执驱动下一轮）。
    """
    task_id = str((evidence[0] or {}).get("task_id", "pkg")) if evidence else "pkg"
    idx = EventIndex(task_id, 0)
    prev_results: list[str] = []
    for e in evidence:
        role = e.get("role")
        eid = e.get("evidence_id")
        if not eid:
            continue
        ev = Event(eid, role or "message",
                   call_id=e.get("tool_call_id"),
                   payload={"content": (e.get("content") or "")[:400],
                            "tool_error": bool(e.get("tool_error")
                                               or e.get("error"))})
        ev.refs.extend(prev_results)
        prev_results = []
        idx._add(ev)
        if role == "assistant":
            for c in e.get("tool_calls") or []:
                cid = str(c.get("id"))
                idx._add(Event(f"call:{cid}", "tool_call", call_id=cid,
                               payload={"name": c.get("name"),
                                         "arguments": c.get("arguments")}))
        elif role == "tool":
            prev_results.append(eid)
            ev.refs.append(f"call:{e.get('tool_call_id')}")
    return idx


def _attr(d, name):
    """dict / 对象 双形取值（fusion Defect 对象与 E2 runner dict 均支持）。"""
    if isinstance(d, dict):
        return d.get(name)
    return getattr(d, name, None)


def anchor_defects(index: "EventIndex",
                   defects: list) -> list[dict]:
    """M4-2 收口第 1 项：fusion 缺陷（schema.Defect）→ 归因输入 dict，
    call_id 解析为事件 ID（fusion round-3/4 输出的缺陷级 evidence_id/
    call_id 与事件索引对齐）。"""
    by_call = {}
    for ev in index.events:
        if ev.call_id:
            by_call.setdefault(str(ev.call_id), ev.event_id)
    out = []
    for d in defects:
        if not isinstance(d, dict):
            cid = getattr(d, "call_id", None)
        else:
            cid = d.get("call_id")
        out.append({
            "defect_id": _attr(d, "defect_id"),
            "dimension": str(_attr(d, "dimension") or "?"),
            "severity": str(_attr(d, "severity") or "?"),
            "confirmed": bool(_attr(d, "confirmed")),
            "actual": _attr(d, "actual"),
            "expected": _attr(d, "expected"),
            "evidence_refs": list(_attr(d, "evidence_refs") or []),
            "event_id": by_call.get(str(cid)) if cid else None,
        })
    return out


def compare_first_error(candidates: list, gold_candidates: dict) -> dict:
    """金标对齐（第 3 项）：candidates=[FirstErrorCandidate…]（本归因器输出，
    event_id 空间=包 evidence_id）；gold_candidates={annotator: evidence_id|null}。

    返回 Top-1 / Top-3 命中（按各标注 Bot 分列；null 标注不计入分母）。
    """
    ranked = [c.event_id for c in candidates]
    top1, top3, n = 0, 0, 0
    per_annotator = {}
    for annot, gold in (gold_candidates or {}).items():
        if not gold:
            continue
        n += 1
        hit1 = bool(ranked) and ranked[0] == gold
        hit3 = gold in ranked[:3]
        per_annotator[annot] = {"top1": hit1, "top3": hit3, "gold": gold}
        top1 += hit1
        top3 += hit3
    return {"top1_hits": top1, "top3_hits": top3, "n_annotated": n,
            "top1_rate": (top1 / n) if n else None,
            "top3_rate": (top3 / n) if n else None,
            "per_annotator": per_annotator}
