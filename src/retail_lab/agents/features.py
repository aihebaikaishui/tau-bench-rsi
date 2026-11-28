"""M2-1 Enhanced Agent 的 7 个可开关模块（Dev Owner）。

设计约束（`docs/M2_CHARTER.md` §2/§3）：

* 模块只使用**对话、工具回执、官方政策原文**与显式配置，不读取 task 的
  evaluation criteria、reward、gold actions 或 Test/Holdout 任何产物；
* 每个模块的 Bad Case 依据只允许 `configs/m2/modules.yaml` 里的
  Dev 30 / Regression 16 任务 ID；
* 所有增强都是确定性的、可复算的；同一输入必须得到同一提示词与同一来源 id；
* 模块全关（B0）时，`EnhancedLLMAgent` 的模型输入与原生 `LLMAgent` 完全一致，
  只多一个不影响模型的消息元数据字段。

实现上不修改上游 τ² 文件：`EnhancedLLMAgent` 覆盖
`_generate_next_message`，在调用 `tau2.utils.llm_utils.generate` 前后插入
模块逻辑。
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml
from tau2.data_model.message import (
    AssistantMessage,
    MultiToolMessage,
    SystemMessage,
    ToolMessage,
    UserMessage,
)
from tau2.environment.tool import Tool

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODULES_PATH = REPO_ROOT / "configs" / "m2" / "modules.yaml"
DEFAULT_GROUPS_PATH = REPO_ROOT / "configs" / "m2" / "groups.yaml"
# M2-6 LOO 组单独成文件：groups.yaml 被 M2-3 标定锚点逐字节冻结，不能加组。
DEFAULT_LOO_GROUPS_PATH = REPO_ROOT / "configs" / "m2" / "groups_loo.yaml"
DEFAULT_SKILLS_PATH = REPO_ROOT / "configs" / "m2" / "skills.yaml"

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


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_json(value: Any) -> str:
    return _sha256_text(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    )


def _text(message: Any) -> str:
    content = getattr(message, "content", None)
    if isinstance(content, str):
        return content
    if content is None:
        return ""
    return str(content)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "section"


@dataclass
class FeatureConfig:
    """7 个模块的启用集合与逐模块依据；可序列化进 frozen。"""

    group: str
    enabled: tuple[str, ...]
    modules: dict[str, dict]
    modules_path: str
    groups_path: str
    modules_sha256: str
    groups_sha256: str
    skills_sha256: str
    config_sha256: str
    skills_snapshot: list[dict] = field(default_factory=list)
    skills_text: str = ""

    def __post_init__(self) -> None:
        if "skills" in self.enabled and not self.skills_snapshot:
            raise ValueError("启用 skills 时必须提供非空 skills_snapshot")

    def to_frozen(self) -> dict:
        bad_cases = {
            name: {
                "dev": list(spec.get("bad_cases", {}).get("dev", [])),
                "regression": list(spec.get("bad_cases", {}).get("regression", [])),
            }
            for name, spec in self.modules.items()
        }
        return {
            "group": self.group,
            "enabled_modules": list(self.enabled),
            "modules_path": self.modules_path,
            "groups_path": self.groups_path,
            "modules_sha256": self.modules_sha256,
            "groups_sha256": self.groups_sha256,
            "skills_sha256": self.skills_sha256,
            "skills_snapshot": copy.deepcopy(self.skills_snapshot),
            "skills_text": self.skills_text,
            "config_sha256": self.config_sha256,
            "module_bad_cases": bad_cases,
            "module_options": {
                name: dict(spec.get("options") or {}) for name, spec in self.modules.items()
            },
            "module_sources": {
                name: list(spec.get("sources") or []) for name, spec in self.modules.items()
            },
        }

    @classmethod
    def from_frozen(cls, data: dict) -> "FeatureConfig":
        modules = {}
        options = data.get("module_options") or {}
        sources = data.get("module_sources") or {}
        bad_cases = data.get("module_bad_cases") or {}
        for name in MODULE_ORDER:
            modules[name] = {
                "description": "",
                "bad_cases": bad_cases.get(name, {}),
                "options": options.get(name, {}),
                "sources": sources.get(name, []),
            }
        skills_snapshot = list(data.get("skills_snapshot") or [])
        skills_text = str(data.get("skills_text") or "")
        skills_sha256 = str(data.get("skills_sha256") or "")
        enabled = tuple(data.get("enabled_modules") or ())
        if "skills" in enabled:
            if not skills_snapshot or not skills_text:
                raise ValueError("frozen 缺少 skills_snapshot/skills_text，无法仅凭 frozen 复现")
            if _sha256_text(skills_text) != skills_sha256:
                raise ValueError("frozen 的 skills_snapshot 与 skills_sha256 不一致")
            parsed = (yaml.safe_load(skills_text) or {}).get("skills") or []
            if parsed != skills_snapshot:
                raise ValueError("frozen 的 skills_snapshot 与 skills_text 不一致")
        return cls(
            group=str(data.get("group") or "B0"),
            enabled=enabled,
            modules=modules,
            modules_path=str(data.get("modules_path") or ""),
            groups_path=str(data.get("groups_path") or ""),
            modules_sha256=str(data.get("modules_sha256") or ""),
            groups_sha256=str(data.get("groups_sha256") or ""),
            skills_sha256=skills_sha256,
            config_sha256=str(data.get("config_sha256") or ""),
            skills_snapshot=skills_snapshot,
            skills_text=skills_text,
        )


def _load_groups_doc(path: Path) -> dict:
    """读组开关文件并校验 `groups` 非空；`group_options` 允许缺省。"""
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    groups = doc.get("groups") or {}
    if not isinstance(groups, dict) or not groups:
        raise ValueError(f"{path} 的 groups 必须是非空映射")
    if not isinstance(doc.get("group_options") or {}, dict):
        raise ValueError(f"{path} 的 group_options 必须是映射")
    return doc


def _resolve_groups_doc(group: str, groups_path: Path) -> tuple[Path, dict]:
    """返回声明该组的文件与内容；LOO 组从独立文件解析，不改 M2-3 冻结锚点。"""
    base = _load_groups_doc(groups_path)
    if group in base["groups"]:
        return groups_path, base
    loo: Optional[dict] = None
    if DEFAULT_LOO_GROUPS_PATH.exists() and DEFAULT_LOO_GROUPS_PATH != groups_path:
        loo = _load_groups_doc(DEFAULT_LOO_GROUPS_PATH)
        overlap = set(loo["groups"]) & set(base["groups"])
        if overlap:
            raise ValueError(
                f"{DEFAULT_LOO_GROUPS_PATH.name} 不得重定义 {groups_path.name} 的组："
                f"{', '.join(sorted(overlap))}"
            )
        if group in loo["groups"]:
            return DEFAULT_LOO_GROUPS_PATH, loo
    available = list(base["groups"]) + (list(loo["groups"]) if loo else [])
    raise ValueError(f"未知组 {group!r}；可用：{', '.join(available)}")


def load_feature_config(
    group: str = "B0",
    modules: Optional[list[str]] = None,
    *,
    modules_path: Path = DEFAULT_MODULES_PATH,
    groups_path: Path = DEFAULT_GROUPS_PATH,
) -> FeatureConfig:
    """读取模块登记表与组开关；`modules` 非空时覆盖组定义（单测/手工用）。"""
    modules_doc = yaml.safe_load(modules_path.read_text(encoding="utf-8")) or {}
    groups_path, groups_doc = _resolve_groups_doc(group, groups_path)
    all_modules = copy.deepcopy(modules_doc.get("modules") or {})
    if not isinstance(all_modules, dict):
        raise ValueError(f"{modules_path} 的 modules 必须是映射")
    groups = groups_doc["groups"]

    enabled = list(modules if modules is not None else groups[group])
    unknown = [name for name in enabled if name not in all_modules]
    if unknown:
        raise ValueError(f"未知模块：{', '.join(unknown)}")
    if len(set(enabled)) != len(enabled):
        raise ValueError("模块列表有重复项")
    if any(name not in MODULE_ORDER for name in enabled):
        # 保持固定顺序，避免提示词因配置书写顺序而漂移。
        raise ValueError("模块不在固定顺序表内")

    group_options = groups_doc.get("group_options") or {}
    if not isinstance(group_options, dict):
        raise ValueError(f"{groups_path} 的 group_options 必须是映射")
    overrides = group_options.get(group) or {}
    for name, options in overrides.items():
        if name not in all_modules:
            raise ValueError(f"group_options[{group}] 引用了未知模块 {name!r}")
        if name not in enabled:
            raise ValueError(f"group_options[{group}] 给未启用模块 {name!r} 配了选项")
        if not isinstance(options, dict):
            raise ValueError(f"group_options[{group}][{name}] 必须是映射")
        all_modules[name].setdefault("options", {}).update(options)

    modules_text = modules_path.read_text(encoding="utf-8")
    groups_text = groups_path.read_text(encoding="utf-8")
    skills_text = DEFAULT_SKILLS_PATH.read_text(encoding="utf-8")
    skills_doc = yaml.safe_load(skills_text) or {}
    skills_snapshot = skills_doc.get("skills") or []
    if not isinstance(skills_snapshot, list):
        raise ValueError(f"{DEFAULT_SKILLS_PATH} 的 skills 必须是列表")
    return FeatureConfig(
        group=group,
        enabled=tuple(name for name in MODULE_ORDER if name in enabled),
        modules=all_modules,
        modules_path=str(modules_path.relative_to(REPO_ROOT)),
        groups_path=str(groups_path.relative_to(REPO_ROOT)),
        modules_sha256=_sha256_text(modules_text),
        groups_sha256=_sha256_text(groups_text),
        skills_sha256=_sha256_text(skills_text),
        config_sha256=_sha256_json(
            {
                "modules_sha256": _sha256_text(modules_text),
                "groups_sha256": _sha256_text(groups_text),
                "skills_sha256": _sha256_text(skills_text),
            }
        ),
        skills_snapshot=skills_snapshot,
        skills_text=skills_text,
    )


def available_feature_groups(*, groups_path: Path = DEFAULT_GROUPS_PATH) -> tuple[str, ...]:
    """按声明顺序返回 B0–B4 与 LOO 组名，供 CLI choices 使用。"""
    names = list(_load_groups_doc(groups_path)["groups"])
    if DEFAULT_LOO_GROUPS_PATH.exists() and DEFAULT_LOO_GROUPS_PATH != groups_path:
        loo = _load_groups_doc(DEFAULT_LOO_GROUPS_PATH)
        overlap = set(loo["groups"]) & set(names)
        if overlap:
            raise ValueError(
                f"{DEFAULT_LOO_GROUPS_PATH.name} 不得重定义 {groups_path.name} 的组："
                f"{', '.join(sorted(overlap))}"
            )
        names.extend(loo["groups"])
    return tuple(str(name) for name in names)


_ENV_VAR = "RETAIL_LAB_FEATURES"


def feature_config_from_env() -> FeatureConfig:
    """从 run_trace 注入的 JSON 读取配置；没有 env 时退回 B0。"""
    import os

    raw = os.environ.get(_ENV_VAR)
    if not raw:
        return load_feature_config("B0")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{_ENV_VAR} 不是合法 JSON：{exc}") from exc
    return FeatureConfig.from_frozen(data)


# ---------------------------------------------------------------------------
# 每个模块
# ---------------------------------------------------------------------------


@dataclass
class FeatureContext:
    config: FeatureConfig
    messages: list
    tools: list[Tool]
    domain_policy: str
    task_id: Optional[str]
    state: dict = field(default_factory=dict)
    addenda: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    results: dict = field(default_factory=dict)
    selected_tools: Optional[list[Tool]] = None
    addendum_text: str = ""
    addendum_sha256: Optional[str] = None
    addendum_chars: int = 0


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


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _collect_state(ctx: FeatureContext) -> None:
    """从对话与工具回执中提取确定性状态（不读 task 金标）。"""
    state = ctx.state
    state.update(_empty_state())  # 每轮从完整历史重建，避免列表跨轮重复累积
    by_id: dict[str, str] = {}
    texts: list[str] = []
    for message in ctx.messages:
        # 持久化的增强 addendum 是 SystemMessage；它不是对话事实，不参与
        # 状态抽取，否则会把自己生成的订单号/金额再读回来形成回环。
        if isinstance(message, SystemMessage):
            continue
        texts.append(_text(message))
        if isinstance(message, AssistantMessage):
            for call in message.tool_calls or []:
                by_id[call.id] = call.name
                state["tool_names"].append(call.name)
                texts.append(json.dumps(call.arguments, ensure_ascii=False))
                if call.name in WRITE_TOOLS:
                    state["write_calls"].append(
                        {"name": call.name, "arguments": call.arguments, "id": call.id}
                    )
        elif isinstance(message, ToolMessage):
            name = by_id.get(message.id, "")
            if name in AUTH_TOOLS and not message.error:
                state["auth_ok"] = True
            if name in WRITE_TOOLS and not message.error:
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

    last_user = next((m for m in reversed(ctx.messages) if isinstance(m, UserMessage)), None)
    last_text = _text(last_user).lower()
    state["last_user_text"] = last_text
    state["confirmed"] = _has_confirmation(last_text)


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

# 这些短语虽然带否定词，但语义是肯定/不介意，先从中性化文本里移除。
_POSITIVE_NEGATION_IDIOMS = (
    r"\bno problem\b",
    r"\bnot a problem\b",
    r"\b(?:do not|don't) mind\b",
    "没问题",
    "没有问题",
)


def _has_confirmation(text: str) -> bool:
    """英文按词边界、中文按子串判断；先做大小写归一与肯定习语白名单。"""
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


class _Module:
    name = ""

    def __init__(self, options: dict):
        self.options = options

    def prepare(self, ctx: FeatureContext) -> tuple[str, list[str]]:
        return "", []

    def post(self, ctx: FeatureContext, assistant: AssistantMessage) -> dict:
        return {}


class DynamicContextModule(_Module):
    name = "dynamic_context"

    def prepare(self, ctx: FeatureContext) -> tuple[str, list[str]]:
        recent = ctx.messages[-int(self.options.get("recent_messages", 8)) :]
        lines = []
        for message in recent:
            # 同上：addendum 本身不进“最近消息”，否则每轮引用上一轮提示词。
            if isinstance(message, SystemMessage):
                continue
            role = getattr(message, "role", "")
            text = re.sub(r"\s+", " ", _text(message)).strip()
            if not text:
                continue
            lines.append(f"- {role}: {text[:220]}")
        state = ctx.state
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
        max_chars = int(self.options.get("max_chars", 2400))
        return text[:max_chars], ["conversation:recent", "state:tracked"]


class SkillsModule(_Module):
    name = "skills"

    def __init__(self, options: dict, skills: Optional[list[dict]] = None):
        super().__init__(options)
        if skills is None:
            doc = yaml.safe_load(DEFAULT_SKILLS_PATH.read_text(encoding="utf-8")) or {}
            skills = list(doc.get("skills") or [])
        self.skills = list(skills)

    def _match(self, text: str) -> list[dict]:
        lowered = text.lower()
        scored = []
        for skill in self.skills:
            hits = sum(1 for trigger in skill.get("triggers", []) if trigger.lower() in lowered)
            if hits:
                scored.append((hits, skill))
        scored.sort(key=lambda pair: -pair[0])
        return [skill for _, skill in scored[: int(self.options.get("max_skills", 2))]]

    def prepare(self, ctx: FeatureContext) -> tuple[str, list[str]]:
        matched = self._match(ctx.state["last_user_text"])
        if not matched:
            return "", []
        blocks = []
        sources = []
        matched_ids = []
        matched_triggers = []
        lowered = ctx.state["last_user_text"]
        for skill in matched:
            steps = "\n".join(f"  {i}. {step}" for i, step in enumerate(skill.get("steps", []), 1))
            blocks.append(f"[{skill['id']}] intent={skill['intent']}\n{steps}")
            sources.append(f"skill:{skill['id']}")
            matched_ids.append(skill["id"])
            for trigger in skill.get("triggers", []):
                if trigger.lower() in lowered:
                    matched_triggers.append(trigger)
        ctx.results["skills"] = {
            "matched": matched_ids,
            "triggers": _dedupe(matched_triggers),
        }
        return (
            "<skills>\n可参考的业务 SOP（来自官方政策与开发经验，不含任务答案）：\n"
            + "\n\n".join(blocks)
            + "\n</skills>",
            sources,
        )


class RagModule(_Module):
    name = "rag"

    def _sections(self, policy: str) -> list[tuple[str, str]]:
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

    @staticmethod
    def _terms(text: str) -> set[str]:
        return {t for t in re.findall(r"[a-z]{3,}", text.lower()) if t not in {"the", "and", "for", "with", "that", "this", "you", "your"}}

    def prepare(self, ctx: FeatureContext) -> tuple[str, list[str]]:
        query = " ".join(
            [_text(m) for m in ctx.messages if isinstance(m, UserMessage)][-3:]
        ) + " " + " ".join(ctx.state["tool_names"])
        terms = self._terms(query)
        scored = []
        for title, body in self._sections(ctx.domain_policy):
            score = len(terms & self._terms(title + " " + body))
            if score:
                scored.append((score, title, body))
        scored.sort(key=lambda item: -item[0])
        picked = scored[: int(self.options.get("top_k", 3))]
        if not picked:
            return "", []
        blocks, sources = [], []
        for idx, (_, title, body) in enumerate(picked):
            sid = f"policy:retail#{idx}-{_slug(title)}"
            body = body[: int(self.options.get("max_chars_per_section", 700))]
            blocks.append(f"[{sid}] {title}\n{body}")
            sources.append(sid)
        return (
            "<policy_retrieval>\n以下片段从当前 domain policy 原文检索，引用时以其为准：\n"
            + "\n\n".join(blocks)
            + "\n</policy_retrieval>",
            sources,
        )


class ToolRoutingModule(_Module):
    name = "tool_routing"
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

    def _intent(self, text: str) -> tuple[str, dict]:
        lowered = text.lower()
        best = ("", {})
        best_hits = 0
        for name, spec in self._INTENTS.items():
            hits = sum(1 for trigger in spec["triggers"] if trigger.lower() in lowered)
            if hits > best_hits:
                best, best_hits = (name, spec), hits
        return best

    def prepare(self, ctx: FeatureContext) -> tuple[str, list[str]]:
        intent, spec = self._intent(ctx.state["last_user_text"])
        if intent:
            guidance = (
                f"<tool_routing>\n当前意图：{intent}。相关写操作工具："
                f"{', '.join(spec['writes'])}；读操作可优先 get_order_details / "
                "get_user_details。写操作前必须先认证并取得用户明确确认。\n</tool_routing>"
            )
            ctx.results["intent"] = intent
        else:
            guidance = (
                "<tool_routing>\n未识别到明确写操作意图；先读用户/订单/商品信息，"
                "不要提前调用写工具。\n</tool_routing>"
            )
            ctx.results["intent"] = None
        ctx.results["strict"] = bool(self.options.get("strict", False))
        return guidance, ["tools:catalog", "intent:rules"]

    def select_tools(self, tools: list[Tool], ctx: FeatureContext) -> list[Tool]:
        if not self.options.get("strict", False):
            return tools
        intent = ctx.results.get("intent")
        writes = set(self._INTENTS.get(intent, {}).get("writes", []))
        if not intent:
            writes = set()
        return [tool for tool in tools if tool.name not in WRITE_TOOLS or tool.name in writes]


class StateTrackingModule(_Module):
    name = "state_tracking"

    def prepare(self, ctx: FeatureContext) -> tuple[str, list[str]]:
        state = ctx.state
        orders = state["orders"][-int(self.options.get("max_orders", 8)) :]
        text = (
            "<state_tracking>\n"
            f"orders={orders or []}; authenticated={state['auth_ok']}; "
            f"explicit_confirmation={state['confirmed']}; "
            f"recent_tools={state['tool_names'][-6:]}; "
            f"write_receipts={state['write_receipts'][-4:]}\n"
            "</state_tracking>"
        )
        return text, ["conversation:entities", "tools:receipts"]


# 所有 M2 run 的 user simulator 都按 language="en" 工作，内部诊断串绝不能写进
# 对用户可见的 content；否则会污染评分。中文兜底只作为代码注释保留，不再使用。
_GUARD_BLOCKED_MESSAGE = (
    "Before I can make that change, I need to verify your identity and get your "
    "explicit confirmation. Could you confirm that you want me to proceed?"
)
# 旧版 self_check 的固定覆写句；仅为兼容旧测试保留，运行时不再使用。
_SELF_CHECK_MESSAGE = (
    "I need to verify those details before I can confirm anything further. "
    "Let me check the order information first."
)


class PolicyGuardModule(_Module):
    name = "policy_guard"
    _REQUIRE_AUTH = WRITE_TOOLS
    _REQUIRE_CONFIRM = WRITE_TOOLS - {"transfer_to_human_agents"}

    def post(self, ctx: FeatureContext, assistant: AssistantMessage) -> dict:
        violations = []
        for call in assistant.tool_calls or []:
            if call.name not in WRITE_TOOLS:
                continue
            if call.name in self._REQUIRE_AUTH and not ctx.state["auth_ok"]:
                violations.append({"tool": call.name, "reason": "missing_authentication"})
            if call.name in self._REQUIRE_CONFIRM and not ctx.state["confirmed"]:
                violations.append({"tool": call.name, "reason": "missing_explicit_confirmation"})
        result = {
            "status": "pass" if not violations else "violation",
            "violations": violations,
            "enforced": bool(self.options.get("enforce", False)),
        }
        if violations and self.options.get("enforce", False):
            blocked = {v["tool"] for v in violations}
            kept = [call for call in (assistant.tool_calls or []) if call.name not in blocked]
            assistant.tool_calls = kept or None
            if not kept:
                assistant.content = _GUARD_BLOCKED_MESSAGE
        return result


class SelfCheckModule(_Module):
    name = "self_check"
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

    @staticmethod
    def _numbers(text: str) -> list[str]:
        """待检金额：用户可见文本里带 $ 的金额（保留 $1,234.56 归一化）。"""
        values = re.findall(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)", text)
        return _dedupe([v.replace(",", "") for v in values])

    @staticmethod
    def _bare_numbers(text: str) -> list[str]:
        """支撑集：工具回执是 JSON，金额通常不带 $，必须用裸数字提取。"""
        values = re.findall(r"(?<![\w.])(\d[\d,]*(?:\.\d{1,2})?)(?![\w.])", text)
        return _dedupe([v.replace(",", "") for v in values])

    def post(self, ctx: FeatureContext, assistant: AssistantMessage) -> dict:
        content = _text(assistant)
        support = "\n".join(
            [_text(m) for m in ctx.messages if isinstance(m, (ToolMessage, UserMessage))]
        )
        support_numbers = set(self._bare_numbers(support))
        issues = []
        for value in self._numbers(content):
            if value not in support_numbers:
                issues.append(
                    {"kind": "unsupported_number", "value": value, "trigger": value}
                )
        lowered = content.lower()
        for word in self._ACTION_CLAIMS:
            if word in lowered and not ctx.state["write_receipts"] and not any(
                call.name in WRITE_TOOLS for call in (assistant.tool_calls or [])
            ):
                issues.append({"kind": "claim_without_receipt", "trigger": word})
                break
        # 关键：self_check 不覆写 assistant.content。金额类告警只做诊断：
        # 计算得出的差额/合计无法从回执逐字验证，若让它触发反馈，每笔报价
        # 都会多烧两轮。只有「声称已执行写操作但没有回执」才进入反馈。
        feedback_issues = [i for i in issues if i["kind"] == "claim_without_receipt"]
        return {
            "status": "pass" if not issues else "warn",
            "issues": issues,
            "feedback_required": bool(feedback_issues),
            "feedback_suppressed_reason": (
                "number_is_diagnostic_only" if issues and not feedback_issues else None
            ),
            "enforced": bool(self.options.get("enforce", False)),
            "overwritten": False,
        }


class FeatureRuntime:
    """按固定顺序运行已启用模块，并产出可写入 trace 的事件。"""

    def __init__(self, config: FeatureConfig):
        self.config = config
        self.state = _empty_state()
        self._self_check_feedback: Optional[str] = None
        # 连续 warn 计数；任一 pass 清零，达到 max_feedback 后 released。
        self._self_check_attempts = 0
        self._modules: dict[str, _Module] = {}
        classes = {
            "dynamic_context": DynamicContextModule,
            "skills": SkillsModule,
            "rag": RagModule,
            "tool_routing": ToolRoutingModule,
            "state_tracking": StateTrackingModule,
            "policy_guard": PolicyGuardModule,
            "self_check": SelfCheckModule,
        }
        for name in config.enabled:
            options = dict(config.modules.get(name, {}).get("options") or {})
            if name == "skills":
                self._modules[name] = SkillsModule(
                    options, skills=config.skills_snapshot
                )
            else:
                self._modules[name] = classes[name](options)

    def prepare(
        self,
        messages: list,
        tools: list[Tool],
        domain_policy: str,
        task_id: Optional[str],
    ) -> tuple[str, FeatureContext]:
        ctx = FeatureContext(
            config=self.config,
            messages=list(messages),
            tools=list(tools),
            domain_policy=domain_policy,
            task_id=task_id,
            state=self.state,
        )
        _collect_state(ctx)
        for name in MODULE_ORDER:
            module = self._modules.get(name)
            if module is None:
                continue
            text, sources = module.prepare(ctx)
            if text:
                ctx.addenda.append(text)
            ctx.sources.extend(sources)
        if self._self_check_feedback:
            ctx.addenda.append(self._self_check_feedback)
            self._self_check_feedback = None
        addendum = "\n\n".join(ctx.addenda)
        ctx.addendum_text = addendum
        ctx.addendum_sha256 = (
            hashlib.sha256(addendum.encode("utf-8")).hexdigest() if addendum else None
        )
        ctx.addendum_chars = len(addendum)
        return addendum, ctx

    def select_tools(self, tools: list[Tool], ctx: FeatureContext) -> list[Tool]:
        routing = self._modules.get("tool_routing")
        if routing is None:
            return tools
        return routing.select_tools(tools, ctx)

    def post(self, ctx: FeatureContext, assistant: AssistantMessage) -> dict:
        event: dict[str, Any] = {
            "enabled_modules": list(self.config.enabled),
            "context_sources": _dedupe(ctx.sources),
            "addendum_sha256": ctx.addendum_sha256,
            "addendum_chars": ctx.addendum_chars,
        }
        for name in MODULE_ORDER:
            module = self._modules.get(name)
            if module is None:
                continue
            result = module.post(ctx, assistant)
            if name == "skills":
                event["skills"] = ctx.results.get("skills", {})
            elif name == "tool_routing":
                event["tool_routing"] = {
                    "intent": ctx.results.get("intent"),
                    "strict": ctx.results.get("strict", False),
                }
            elif name == "policy_guard":
                event["policy_guard"] = result
            elif name == "self_check":
                if result.get("issues") and result.get("enforced", False):
                    if not result.get("feedback_required", False):
                        result["feedback_sent"] = False
                    else:
                        self._self_check_attempts += 1
                        max_feedback = int(
                            self._modules[name].options.get("max_feedback", 2)
                        )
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
                    "orders": list(ctx.state["orders"]),
                    "authenticated": ctx.state["auth_ok"],
                    "explicit_confirmation": ctx.state["confirmed"],
                }
        return event


# ---------------------------------------------------------------------------
# 配置校验：只允许 Dev 30 + Regression 16 的 Bad Case
# ---------------------------------------------------------------------------


def validate_feature_config(
    config: FeatureConfig, splits_dir: Path = REPO_ROOT / "data" / "splits" / "retail50"
) -> dict:
    """校验模块登记表不越界；返回实际命中的 Dev/Regression 任务集合。

    规则（`docs/M2_CHARTER.md` §2）：每个模块至少有一个 Dev 与一个 Regression
    依据；全部依据必须落在 dev/regression，且与 test/holdout 交集为空。
    这里只读冻结的 split 清单，不读任何轨迹或金标。
    """
    def _ids(name: str) -> set[str]:
        payload = json.loads((splits_dir / f"{name}.json").read_text(encoding="utf-8"))
        return {str(task_id) for task_id in payload["task_ids"]}

    dev = _ids("dev")
    regression = _ids("regression")
    forbidden = _ids("test") | _ids("holdout")
    errors: list[str] = []
    observed_dev: set[str] = set()
    observed_reg: set[str] = set()
    for name in MODULE_ORDER:
        if name not in config.modules:
            errors.append(f"{name}: 模块登记表缺失")
            continue
        bad_cases = config.modules.get(name, {}).get("bad_cases") or {}
        module_dev = {str(x) for x in bad_cases.get("dev", [])}
        module_reg = {str(x) for x in bad_cases.get("regression", [])}
        if not module_dev:
            errors.append(f"{name}: 缺少 Dev Bad Case")
        if not module_reg:
            errors.append(f"{name}: 缺少 Regression Bad Case")
        leaked = (module_dev | module_reg) & forbidden
        if leaked:
            errors.append(f"{name}: 引用了 Test/Holdout 任务 {sorted(leaked)}")
        not_dev = module_dev - dev
        if not_dev:
            errors.append(f"{name}: Dev 依据不在 dev split：{sorted(not_dev)}")
        not_reg = module_reg - regression
        if not_reg:
            errors.append(f"{name}: Regression 依据不在 regression split：{sorted(not_reg)}")
        observed_dev |= module_dev
        observed_reg |= module_reg
    if errors:
        raise ValueError("；".join(errors))
    return {"dev": sorted(observed_dev), "regression": sorted(observed_reg)}
