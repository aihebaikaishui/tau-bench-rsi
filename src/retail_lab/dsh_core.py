"""C1 中性 core：7 模块判定逻辑的 DSH 侧重述（M3 G3，ADR-0020 方案 A）。

设计约束（docs/DESIGN.md §9.1.2 / §9.3）：

* 核心零 tau2 import：`rg "from tau2|import tau2" src/retail_lab/dsh_core.py` = 0。
  所有输入用本模块的中性数据类（MessageView/ToolCallView/ToolView）。
* 判定语义与 `retail_lab.agents.features` 逐字段一致：同一输入必须产出同一
  addendum 文本、source 列表、guard 决定、self_check 事件（单测逐项 parity）。
* 决策在核心、执行在 runtime：`policy_guard` 只返回 kept_call_ids /
  fallback_text，不直接改任何消息；工具执行归 DSH loop 经 bridge MCP（§9.2）。
* 状态每轮从全历史重建（与 `_collect_state` 同口径），无跨轮隐藏态。
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional

# 与 features.py 常量同值；此处复制而不 import，是为了让核心对 τ² 侧模块
# 文件保持零依赖（features.py import tau2）。任何常量漂移由 parity 单测
# （test_*_matches_tau2）立即暴露。
MODULE_ORDER = (
    "dynamic_context",
    "skills",
    "rag",
    "tool_routing",
    "state_tracking",
    "policy_guard",
    "self_check",
)

AUTH_TOOLS = frozenset(
    {
        "find_user_id_by_name_zip",
        "find_user_id_by_email",
        "get_user_details",
    }
)

WRITE_TOOLS = frozenset(
    {
        "cancel_pending_order",
        "exchange_delivered_order_items",
        "return_delivered_order_items",
        "modify_pending_order_address",
        "modify_pending_order_items",
        "modify_pending_order_payment",
        "modify_user_address",
        "transfer_to_human_agents",
    }
)

CONFIRM_WORDS = (
    "yes",
    "yep",
    "yeah",
    "confirm",
    "confirmed",
    "go ahead",
    "please do",
    "proceed",
    "sure",
    "okay",
    "ok",
    "that's right",
    "correct",
    "对的",
    "可以",
    "确认",
    "好的",
    "行的",
)

_NEGATION_PATTERNS = (
    r"\bnot\b",
    r"\bnever\b",
    r"\bno\b",
    r"n't\b",
    "不",
    "没",
    "别",
    "无需",
    "不用",
)

_POSITIVE_NEGATION_IDIOMS = (
    r"\bno problem\b",
    r"\bnot a problem\b",
    r"\b(?:do not|don't) mind\b",
    "没问题",
    "没有问题",
)

_GUARD_BLOCKED_MESSAGE = (
    "Before I can make that change, I need to verify your identity and get your "
    "explicit confirmation. Could you confirm that you want me to proceed?"
)

# intents 与 tool_routing 同构；键序固定保证同输入同输出。
_INTENTS = {
    "exchange": {"triggers": ["exchange", "swap", "换货"], "writes": ["exchange_delivered_order_items"]},
    "return": {"triggers": ["return", "refund", "退货", "退款"], "writes": ["return_delivered_order_items"]},
    "cancel": {"triggers": ["cancel", "取消"], "writes": ["cancel_pending_order"]},
    "modify": {
        "triggers": ["modify", "change", "修改", "改地址", "改支付"],
        "writes": [
            "modify_pending_order_items",
            "modify_pending_order_address",
            "modify_pending_order_payment",
        ],
    },
    "address": {"triggers": ["default address", "my address", "默认地址"], "writes": ["modify_user_address"]},
    "transfer": {"triggers": ["human", "agent", "转人工", "真人"], "writes": ["transfer_to_human_agents"]},
}

_ACTION_CLAIMS = (
    "cancelled",
    "canceled",
    "refunded",
    "returned",
    "exchanged",
    "modified",
    "updated",
    "已取消",
    "已退款",
    "已退货",
    "已换货",
    "已修改",
    "已更新",
)


# ---------------------------------------------------------------------------
# 中性数据类（features.py 的 τ² 消息 → 此处的 view；两侧适配器负责映射）
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ToolCallView:
    id: str
    name: str
    arguments: dict


@dataclass(frozen=True)
class MessageView:
    role: str  # system / user / assistant / tool
    content: str = ""
    tool_calls: tuple[ToolCallView, ...] = ()
    tool_call_id: Optional[str] = None
    is_error: bool = False

    @property
    def id(self) -> Optional[str]:
        """工具消息的 id（与 τ² ToolMessage.id 对齐）。"""
        return self.tool_call_id


@dataclass(frozen=True)
class ToolView:
    name: str
    description: str = ""
    parameters: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# 状态抽取（_collect_state 同口径）
# ---------------------------------------------------------------------------


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _empty_state() -> dict:
    return {
        "orders": [],
        "emails": [],
        "zips": [],
        "auth_ok": False,
        "confirmed": False,
        "last_user_text": "",
        "tool_names": [],
        "write_calls": [],
        "write_receipts": [],
    }


def _has_confirmation(text: str) -> bool:
    text = text.lower()
    scrubbed = text
    for pattern in _POSITIVE_NEGATION_IDIOMS:
        scrubbed = re.sub(pattern, " ", scrubbed)
    if any(re.search(pattern, scrubbed) for pattern in _NEGATION_PATTERNS):
        return False
    for word in CONFIRM_WORDS:
        if word.isascii():
            if re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", text):
                return True
        elif word in text:
            return True
    return False


def collect_state(messages: list[MessageView], state: Optional[dict] = None) -> dict:
    """从全历史重建确定性状态（与 features._collect_state 同口径）。

    τ² 侧跳过 SystemMessage（addendum 回环防护）；此处对应用 role=="system"
    跳过。auth_ok 由 AUTH_TOOLS 成功回执置位；confirmed 由最后一条 user 消息
    的确认词判定。
    """
    state = state if state is not None else _empty_state()
    state.update(_empty_state())
    by_id: dict[str, str] = {}
    texts: list[str] = []
    for message in messages:
        if message.role == "system":
            continue
        texts.append(message.content)
        if message.role == "assistant":
            for call in message.tool_calls:
                by_id[call.id] = call.name
                state["tool_names"].append(call.name)
                texts.append(json.dumps(call.arguments, ensure_ascii=False))
                if call.name in WRITE_TOOLS:
                    state["write_calls"].append(
                        {"name": call.name, "arguments": call.arguments, "id": call.id}
                    )
        elif message.role == "tool":
            name = by_id.get(message.tool_call_id or "", "")
            if name in AUTH_TOOLS and not message.is_error:
                state["auth_ok"] = True
            if name in WRITE_TOOLS and not message.is_error:
                state["write_receipts"].append(name)
    combined = "\n".join(texts)
    state["orders"] = _dedupe(
        state["orders"] + re.findall(r"\bW\d{6,}\b", combined, flags=re.IGNORECASE)
    )
    state["emails"] = _dedupe(
        state["emails"] + re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", combined)
    )
    state["zips"] = _dedupe(state["zips"] + re.findall(r"\b\d{5}\b", combined))
    state["tool_names"] = _dedupe(state["tool_names"])
    last_user = next(
        (m for m in reversed(messages) if m.role == "user"), None
    )
    last_text = (last_user.content if last_user else "").lower()
    state["last_user_text"] = last_text
    state["confirmed"] = _has_confirmation(last_text)
    return state


# ---------------------------------------------------------------------------
# prepare 文本生成（5 个 context 模块，与 features 同构）
# ---------------------------------------------------------------------------


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "section"


def dynamic_context_text(
    messages: list[MessageView], state: dict, options: Optional[dict] = None
) -> tuple[str, list[str]]:
    options = options or {}
    recent = messages[-int(options.get("recent_messages", 8)) :]
    lines = []
    for message in recent:
        if message.role == "system":
            continue
        text = re.sub(r"\s+", " ", message.content).strip()
        if not text:
            continue
        lines.append(f"- {message.role}: {text[:220]}")
    state_lines = [
        f"- authenticated: {'yes' if state['auth_ok'] else 'no'}",
        f"- explicit_confirmation: {'yes' if state['confirmed'] else 'no'}",
        f"- orders: {', '.join(state['orders']) or 'none'}",
        f"- emails: {', '.join(state['emails']) or 'none'}",
    ]
    text = (
        "<dynamic_context>\n"
        "当前对话状态（由本地确定性跟踪生成，仅用于提醒，不是事实来源）：\n"
        + "\n".join(state_lines)
        + "\n最近消息：\n"
        + ("\n".join(lines) or "- none")
        + "\n</dynamic_context>"
    )
    return text[: int(options.get("max_chars", 2400))], [
        "conversation:recent",
        "state:tracked",
    ]


def _policy_sections(policy: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    title = "overview"
    buf: list[str] = []
    for line in policy.splitlines():
        if line.startswith("## "):
            if buf:
                sections.append((title, "\n".join(buf).strip()))
            title = line[3:].strip()
            buf = []
        else:
            buf.append(line)
    if buf:
        sections.append((title, "\n".join(buf).strip()))
    return [(title, body) for title, body in sections if body]


def _terms(text: str) -> set[str]:
    return {
        t
        for t in re.findall(r"[a-z]{3,}", text.lower())
        if t not in {"the", "and", "for", "with", "that", "this", "you", "your"}
    }


def rag_text(
    messages: list[MessageView],
    state: dict,
    domain_policy: str,
    options: Optional[dict] = None,
) -> tuple[str, list[str]]:
    options = options or {}
    query = (
        " ".join([m.content for m in messages if m.role == "user"][-3:])
        + " "
        + " ".join(state["tool_names"])
    )
    terms = _terms(query)
    scored = []
    for title, body in _policy_sections(domain_policy):
        score = len(terms & _terms(title + " " + body))
        if score:
            scored.append((score, title, body))
    scored.sort(key=lambda item: -item[0])
    picked = scored[: int(options.get("top_k", 3))]
    if not picked:
        return "", []
    blocks, sources = [], []
    for idx, (_, title, body) in enumerate(picked):
        sid = f"policy:retail#{idx}-{_slug(title)}"
        body = body[: int(options.get("max_chars_per_section", 700))]
        blocks.append(f"[{sid}] {title}\n{body}")
        sources.append(sid)
    return (
        "<policy_retrieval>\n以下片段从当前 domain policy 原文检索，引用时以其为准：\n"
        + "\n\n".join(blocks)
        + "\n</policy_retrieval>",
        sources,
    )


def tool_routing_intent(text: str) -> tuple[str, dict]:
    lowered = text.lower()
    best = ("", {})
    best_hits = 0
    for name, spec in _INTENTS.items():
        hits = sum(1 for trigger in spec["triggers"] if trigger.lower() in lowered)
        if hits > best_hits:
            best, best_hits = (name, spec), hits
    return best


def tool_routing_text(
    state: dict, options: Optional[dict] = None
) -> tuple[str, list[str], dict]:
    """返回 (guidance, sources, results)；results 供 select_names 与事件用。"""
    options = options or {}
    intent, spec = tool_routing_intent(state["last_user_text"])
    if intent:
        guidance = (
            f"<tool_routing>\n当前意图：{intent}。相关写操作工具："
            f"{', '.join(spec['writes'])}；读操作可优先 get_order_details / "
            "get_user_details。写操作前必须先认证并取得用户明确确认。\n</tool_routing>"
        )
    else:
        guidance = (
            "<tool_routing>\n未识别到明确写操作意图；先读用户/订单/商品信息，"
            "不要提前调用写工具。\n</tool_routing>"
        )
    results = {
        "intent": intent or None,
        "strict": bool(options.get("strict", False)),
    }
    return guidance, ["tools:catalog", "intent:rules"], results


def select_tool_names(
    tool_names: list[str], results: dict
) -> list[str]:
    """tool_routing.select_tools 的按名版本：strict 时按意图裁剪写工具。"""
    if not results.get("strict", False):
        return list(tool_names)
    intent = results.get("intent")
    writes = set(_INTENTS.get(intent, {}).get("writes", []))
    if not intent:
        writes = set()
    return [n for n in tool_names if n not in WRITE_TOOLS or n in writes]


def state_tracking_text(state: dict, options: Optional[dict] = None) -> tuple[str, list[str]]:
    options = options or {}
    orders = state["orders"][-int(options.get("max_orders", 8)) :]
    text = (
        "<state_tracking>\n"
        f"orders={orders or []}; authenticated={state['auth_ok']}; "
        f"explicit_confirmation={state['confirmed']}; "
        f"recent_tools={state['tool_names'][-6:]}; "
        f"write_receipts={state['write_receipts'][-4:]}\n"
        "</state_tracking>"
    )
    return text, ["conversation:entities", "tools:receipts"]


def skills_text(
    skills: list[dict], last_user_text: str, options: Optional[dict] = None
) -> tuple[str, list[str], dict]:
    """返回 (addendum, sources, results)；与 SkillsModule.prepare 同口径。"""
    options = options or {}
    lowered = last_user_text.lower()
    scored = []
    for skill in skills:
        hits = sum(1 for t in skill.get("triggers", []) if t.lower() in lowered)
        if hits:
            scored.append((hits, skill))
    scored.sort(key=lambda pair: -pair[0])
    matched = [skill for _, skill in scored[: int(options.get("max_skills", 2))]]
    if not matched:
        return "", [], {}
    blocks, sources = [], []
    matched_ids, matched_triggers = [], []
    for skill in matched:
        steps = "\n".join(
            f"  {i}. {step}" for i, step in enumerate(skill.get("steps", []), 1)
        )
        blocks.append(f"[{skill['id']}] intent={skill['intent']}\n{steps}")
        sources.append(f"skill:{skill['id']}")
        matched_ids.append(skill["id"])
        for trigger in skill.get("triggers", []):
            if trigger.lower() in lowered:
                matched_triggers.append(trigger)
    results = {"matched": matched_ids, "triggers": _dedupe(matched_triggers)}
    return (
        "<skills>\n可参考的业务 SOP（来自官方政策与开发经验，不含任务答案）：\n"
        + "\n\n".join(blocks)
        + "\n</skills>",
        sources,
        results,
    )


# ---------------------------------------------------------------------------
# post 判定（policy_guard / self_check，返回决定，不改消息）
# ---------------------------------------------------------------------------


def policy_guard_decide(
    tool_calls: tuple[ToolCallView, ...], state: dict, options: Optional[dict] = None
) -> dict:
    """与 PolicyGuardModule.post 同判定；不修改输入。

    返回 `{status, violations, enforced, kept_call_ids, fallback_text}`：
    runtime 适配器按 kept_call_ids 写回各自消息结构；全部被拦时
    fallback_text = _GUARD_BLOCKED_MESSAGE。
    """
    options = options or {}
    violations = []
    require_confirm = WRITE_TOOLS - {"transfer_to_human_agents"}
    for call in tool_calls:
        if call.name not in WRITE_TOOLS:
            continue
        if not state["auth_ok"]:
            violations.append({"tool": call.name, "reason": "missing_authentication"})
        if call.name in require_confirm and not state["confirmed"]:
            violations.append(
                {"tool": call.name, "reason": "missing_explicit_confirmation"}
            )
    enforced = bool(options.get("enforce", False))
    result = {
        "status": "pass" if not violations else "violation",
        "violations": violations,
        "enforced": enforced,
        "kept_call_ids": [c.id for c in tool_calls],
        "fallback_text": None,
    }
    if violations and enforced:
        blocked = {v["tool"] for v in violations}
        kept = [c for c in tool_calls if c.name not in blocked]
        result["kept_call_ids"] = [c.id for c in kept]
        if not kept:
            result["fallback_text"] = _GUARD_BLOCKED_MESSAGE
    return result


def _check_numbers(text: str) -> list[str]:
    values = re.findall(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)", text)
    return _dedupe([v.replace(",", "") for v in values])


def _check_bare_numbers(text: str) -> list[str]:
    values = re.findall(r"(?<![\w.])(\d[\d,]*(?:\.\d{1,2})?)(?![\w.])", text)
    return _dedupe([v.replace(",", "") for v in values])


def self_check_decide(
    assistant: MessageView,
    messages: list[MessageView],
    state: dict,
    options: Optional[dict] = None,
) -> dict:
    """与 SelfCheckModule.post 同判定；不覆写，只返回事件。"""
    options = options or {}
    content = assistant.content
    support = "\n".join(
        m.content for m in messages if m.role in ("tool", "user")
    )
    support_numbers = set(_check_bare_numbers(support))
    issues = []
    for value in _check_numbers(content):
        if value not in support_numbers:
            issues.append({"kind": "unsupported_number", "value": value, "trigger": value})
    lowered = content.lower()
    for word in _ACTION_CLAIMS:
        if word in lowered and not state["write_receipts"] and not any(
            call.name in WRITE_TOOLS for call in assistant.tool_calls
        ):
            issues.append({"kind": "claim_without_receipt", "trigger": word})
            break
    feedback_issues = [i for i in issues if i["kind"] == "claim_without_receipt"]
    return {
        "status": "pass" if not issues else "warn",
        "issues": issues,
        "feedback_required": bool(feedback_issues),
        "feedback_suppressed_reason": (
            "number_is_diagnostic_only" if issues and not feedback_issues else None
        ),
        "enforced": bool(options.get("enforce", False)),
        "overwritten": False,
    }


# ---------------------------------------------------------------------------
# DshRuntime：编排（与 FeatureRuntime.prepare/select_tools/post 同构）
# ---------------------------------------------------------------------------


class DshRuntime:
    """一个实例 = 一个 (task, trial) 会话的 7 模块编排（DSH 侧）。

    与 `FeatureRuntime` 的差异只在 IO 形状：输入输出全是中性 view / dict，
    不 import tau2。模块顺序、事件字段、self_check 反馈计数与 τ² 侧一致。
    """

    def __init__(self, config, skills: Optional[list[dict]] = None):
        # config 为 retail_lab.agents.features.FeatureConfig（配置加载属
        # 基础设施，两侧共用同一份 YAML 与 frozen 口径，不算 tau2 依赖）。
        self.config = config
        self.state = _empty_state()
        self._self_check_feedback: Optional[str] = None
        self._self_check_attempts = 0
        self.skills = list(skills if skills is not None else config.skills_snapshot)

    def _module_options(self, name: str) -> dict:
        spec = self.config.modules.get(name, {})
        return dict(spec.get("options") or {})

    def prepare(
        self,
        messages: list[MessageView],
        domain_policy: str,
        task_id: Optional[str],
    ) -> tuple[str, dict]:
        """按 MODULE_ORDER 运行 prepare 段；返回 (addendum, ctx_like)。

        ctx_like 含 state/results/sources/addendum_* 字段，供 select_names 与
        post 使用；事件组装在 post。
        """
        self.state = collect_state(messages, self.state)
        sources: list[str] = []
        addenda: list[str] = []
        results: dict[str, Any] = {}
        for name in MODULE_ORDER:
            if name not in self.config.enabled:
                continue
            options = self._module_options(name)
            if name == "dynamic_context":
                text, src = dynamic_context_text(messages, self.state, options)
            elif name == "skills":
                text, src, res = skills_text(
                    self.skills, self.state["last_user_text"], options
                )
                if res:
                    results["skills"] = res
            elif name == "rag":
                text, src = rag_text(messages, self.state, domain_policy, options)
            elif name == "tool_routing":
                text, src, res = tool_routing_text(self.state, options)
                results["intent"] = res["intent"]
                results["strict"] = res["strict"]
            elif name == "state_tracking":
                text, src = state_tracking_text(self.state, options)
            else:
                # policy_guard / self_check 无 prepare 段
                continue
            if text:
                addenda.append(text)
            sources.extend(src)
        if self._self_check_feedback:
            addenda.append(self._self_check_feedback)
            self._self_check_feedback = None
        addendum = "\n\n".join(addenda)
        ctx_like = {
            "config": self.config,
            "messages": list(messages),
            "domain_policy": domain_policy,
            "task_id": task_id,
            "state": self.state,
            "addenda": addenda,
            "sources": sources,
            "results": results,
            "addendum_text": addendum,
            "addendum_sha256": (
                hashlib.sha256(addendum.encode("utf-8")).hexdigest()
                if addendum
                else None
            ),
            "addendum_chars": len(addendum),
        }
        return addendum, ctx_like

    def select_names(self, tool_names: list[str], ctx_like: dict) -> list[str]:
        if "tool_routing" not in self.config.enabled:
            return list(tool_names)
        return select_tool_names(tool_names, ctx_like["results"])

    def post(self, ctx_like: dict, assistant: MessageView) -> dict:
        event: dict[str, Any] = {
            "enabled_modules": list(self.config.enabled),
            "context_sources": _dedupe(ctx_like["sources"]),
            "addendum_sha256": ctx_like["addendum_sha256"],
            "addendum_chars": ctx_like["addendum_chars"],
        }
        # C1-1（复核 60 MAJOR）：τ² 侧 FeatureRuntime.post 先 policy_guard
        # （原位移除 blocked 调用、必要时换 content），self_check 看到的是
        # 清理后的消息。C1 的 guard 不改输入，因此这里在进 self_check 前
        # 先把 guard 决定**应用到本地视图副本**（kept_call_ids 过滤、全拦时
        # content=fallback_text），保证 self_check 与 τ² 同序同输入。
        # 输入 assistant 本身永不变异（MessageView frozen）；驱动后续按
        # event["policy_guard"] 的 kept_call_ids/fallback_text 写回。
        effective = assistant
        for name in MODULE_ORDER:
            if name not in self.config.enabled:
                continue
            options = self._module_options(name)
            if name == "skills":
                event["skills"] = ctx_like["results"].get("skills", {})
            elif name == "tool_routing":
                event["tool_routing"] = {
                    "intent": ctx_like["results"].get("intent"),
                    "strict": ctx_like["results"].get("strict", False),
                }
            elif name == "policy_guard":
                result = policy_guard_decide(
                    effective.tool_calls, ctx_like["state"], options
                )
                event["policy_guard"] = result
                if result["enforced"] and (
                    len(result["kept_call_ids"]) != len(effective.tool_calls)
                    or result["fallback_text"] is not None
                ):
                    kept_ids = set(result["kept_call_ids"])
                    kept_calls = tuple(
                        c for c in effective.tool_calls if c.id in kept_ids
                    )
                    effective = MessageView(
                        role=assistant.role,
                        content=(
                            result["fallback_text"]
                            if result["fallback_text"] is not None
                            else effective.content
                        ),
                        tool_calls=kept_calls,
                        tool_call_id=assistant.tool_call_id,
                        is_error=assistant.is_error,
                    )
            elif name == "self_check":
                result = self_check_decide(
                    effective, ctx_like["messages"], ctx_like["state"], options
                )
                if result.get("issues") and result.get("enforced", False):
                    if not result.get("feedback_required", False):
                        result["feedback_sent"] = False
                    else:
                        self._self_check_attempts += 1
                        max_feedback = int(options.get("max_feedback", 2))
                        if self._self_check_attempts <= max_feedback:
                            details = "；".join(
                                f"{item['kind']}={item.get('value') or item.get('trigger')}"
                                for item in result["issues"]
                            )
                            self._self_check_feedback = (
                                "<self_check_feedback>\n"
                                f"Your previous reply contained unsupported details: {details}. "
                                "Verify them with the tools or use only confirmed facts; "
                                "do not repeat the same confirmation sentence.\n"
                                "</self_check_feedback>"
                            )
                            result["feedback_sent"] = True
                        else:
                            result["feedback_sent"] = False
                            result["released"] = True
                else:
                    self._self_check_attempts = 0
                    result["feedback_sent"] = False
                event["self_check"] = result
            elif name == "state_tracking":
                event["state_tracking"] = {
                    "orders": list(ctx_like["state"]["orders"]),
                    "authenticated": ctx_like["state"]["auth_ok"],
                    "explicit_confirmation": ctx_like["state"]["confirmed"],
                }
        return event


# ---------------------------------------------------------------------------
# 工具调用请求构造（C1 → bridge）
# ---------------------------------------------------------------------------


def build_tool_call_requests(
    kept_calls: list[ToolCallView],
    *,
    env_context: Optional[dict] = None,
    call_context: Optional[dict] = None,
) -> list[dict]:
    """把 guard 放行后的调用构造成 bridge tools/call 请求。

    路由与 §9.2 一致：优先显式 call_context（arguments._context），否则依赖
    进程 env（RETAIL_MCP_TASK，由驱动注入，不进请求体）；两者同给时由 bridge
    冲突即拒，这里不做裁决。返回 [{name, arguments}] 列表。
    """
    out = []
    for call in kept_calls:
        arguments = dict(call.arguments)
        if call_context is not None and "_context" not in arguments:
            arguments["_context"] = dict(call_context)
        out.append({"name": call.name, "arguments": arguments})
    return out
