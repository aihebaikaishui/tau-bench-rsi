"""MCP bridge 核心：Retail 工具的白名单暴露与 per-task DB 路由（M3-1，零成本）。

设计（依据锁定源码，不凭印象）：

* 工具清单来自 `tau2.domains.retail.environment.get_environment()` 的
  `Environment.get_tools()`（`environment.py:77`），上游共 16 个 retail
  工具（实测）；mutating 分类用 `ToolKit.tool_mutates_state()`
  （`toolkit.py:202-209`，`@is_tool` 写死 `MUTATES_STATE_ATTR`）。
* 执行走 `Environment.get_response(ToolCall)`（`environment.py:473-490`），
  与 τ² orchestrator `_execute_tool_calls`（`orchestrator.py:327-339`）
  同一条路径：执行 + `sync_tools()`，异常转 `error=True` 的 ToolMessage。
  这保证「DB 只在 τ² environment 侧执行一次」且语义与 B 组一致。
* task 初始状态用 `Environment.set_state`（`environment.py:293-…`），
  与上游 orchestrator `initialize()` 的调用方式一致
  （`orchestrator.py:507-528`：initialization_data / initialization_actions /
  message_history=[]）。
* per-task 隔离：`get_environment()` 不传 db 时 `RetailDB.load` 全新加载、
  传 db 时 `model_copy(deep=True)`（`retail/environment.py:22-30`），
  实测两个 Environment 实例互不泄漏（tests 里再验一次）。
* 白名单：只允许 `get_tools()` 返回的名字。名字带路径分隔符、以 `/` 或盘符
  开头、或是保留名（shell/file/read_data_data 等）直接拒绝，且这类拒绝
  记入 `denied` 台账（负向测试 ②：读 `data/`/shell/file 必须失败）。
* 环境方法直调（负向测试 ③）：MCP 协议里根本没有「方法」通道，bridge
  收到的所有请求都是 `tools/call {name, arguments}`，name 必须先过白名单，
  因此 `set_state` / `make_tool_call` 等 Environment 方法天然不可达；
  同时显式把 `make_tool_call`/`set_state`/`sync_tools`/`get_db_hash` 加入
  拒绝名单，静态可见。

不 import DSH 任何代码：协议层（JSON-RPC over stdio）自实现，DSH 只需按
MCP 客户端连接。本文件不落任何密钥、不写 experiments/**。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, Optional

from retail_lab.trace import canonical_json, sha256_canonical

# ---------------------------------------------------------------------------
# 上游 import 集中在此（bridge 属 τ² 侧适配，允许 import tau2）。
# ---------------------------------------------------------------------------


def _import_upstream():
    from tau2.data_model.message import ToolCall  # noqa: PLC0415
    from tau2.domains.retail.environment import (  # noqa: PLC0415
        get_environment,
        get_tasks,
    )

    return ToolCall, get_environment, get_tasks


_TOOL_CACHE: dict[str, tuple[Any, Any]] = {}


# 白名单之外的保留名：显式拒绝（负向测试 ③ 的静态证据）。
RESERVED_NAMES = frozenset(
    {
        # Environment / DB 内部方法：直调会在 τ² 侧绕过工具语义（负向测试 ③）
        "set_state",
        "make_tool_call",
        "sync_tools",
        "get_db_hash",
        # 明显的 shell/file 通道（负向测试 ②）
        "shell",
        "bash",
        "system",
        "exec",
        "run_command",
        "read_file",
        "write_file",
        "list_directory",
    }
)


def _is_forbidden_name(name: str) -> bool:
    """负向测试 ②：名字像路径 / shell / file 访问就拒绝。"""
    if not name or not isinstance(name, str):
        return True
    if name in RESERVED_NAMES:
        return True
    if "/" in name or "\\" in name or name.startswith(".") or ".." in name:
        return True
    if len(name) > 128:  # 乱塞超长名按拒绝处理
        return True
    return False


@dataclass
class DeniedCall:
    """被拒绝的调用（进入 trace 的结构化证据）。"""

    name: str
    reason: str
    arguments_sha256: str
    at: str
    route_source: Optional[str] = None

    def record(self) -> dict:
        out = {
            "record_kind": "mcp_denied_call",
            "name": self.name,
            "reason": self.reason,
            "arguments_sha256": self.arguments_sha256,
            "at": self.at,
        }
        if self.route_source is not None:
            out["route_source"] = self.route_source
        return out


@dataclass
class ExecutedCall:
    """成功执行的一次工具调用（对齐用）。"""

    task_id: str
    trial: int
    name: str
    arguments: dict
    ok: bool
    mutates: bool
    call_seq: int
    route_source: str = "unknown"

    def record(self) -> dict:
        return {
            "record_kind": "mcp_tool_call",
            "task_id": self.task_id,
            "trial": self.trial,
            "name": self.name,
            "arguments_sha256": hashlib.sha256(
                json.dumps(self.arguments, sort_keys=True).encode()
            ).hexdigest(),
            "ok": self.ok,
            "mutates_state": self.mutates,
            "call_seq": self.call_seq,
            "route_source": self.route_source,
        }


def _now() -> str:
    from datetime import datetime, timezone  # noqa: PLC0415

    return datetime.now(timezone.utc).isoformat()


def _db_canon(obj: Any) -> Any:
    """db-canon-v1：键排序、浮点 round 6、对象列表按 canonical 字符串排序。

    与 scripts/run_trace.py 的 `_db_canon` 保持一致；最终哈希复用
    `retail_lab.trace.sha256_canonical`（`canonical_json` 用
    `separators=(",", ":")`），保证与 run_trace 的 db_snapshot.db_sha256
    同一口径（复核 54-1）。
    """
    if isinstance(obj, dict):
        return {str(k): _db_canon(obj[k]) for k in sorted(obj, key=str)}
    if isinstance(obj, list):
        items = [_db_canon(x) for x in obj]
        if all(isinstance(x, dict) for x in items):
            return sorted(items, key=canonical_json)
        return items
    if isinstance(obj, float):
        return round(obj, 6)
    return obj


def db_canonical_sha256(db_dump: Any) -> str:
    """与 scripts/run_trace.py 的 db-canon-v1 同口径（复核 54-1 修正）。"""
    return sha256_canonical(_db_canon(db_dump))


@dataclass
class RetailBridge:
    """单进程 bridge：按 (task_id, trial) 路由到独立 Environment。"""

    envs: dict[tuple[str, int], Any] = field(default_factory=dict)
    tool_names: frozenset = frozenset()
    denied: list[DeniedCall] = field(default_factory=list)
    calls: list[ExecutedCall] = field(default_factory=list)
    # 进程级固定路由（B 通道，RETAIL_MCP_TASK="task_id:trial"，由
    # __main__.py make_bridge 启动时解析校验后注入；无则 None）。
    # 显式字段（复核 54-6），getattr 兼容路径保留。
    env_context: Optional[dict] = None
    _call_seq: int = 0

    def __post_init__(self) -> None:
        _, get_environment, _get_tasks = _import_upstream()
        env = get_environment()  # 仅用于枚举工具白名单（fresh DB）
        self.tool_names = frozenset(t.name for t in env.get_tools())
        self._env_factory = get_environment
        self._mutates_cache: dict[str, bool] = {
            name: env.tools.tool_mutates_state(name) for name in self.tool_names
        }

    # -- per-task 路由 ------------------------------------------------------

    def env_for(self, task_id: str, trial: int) -> Any:
        """每个 (task,trial) 独立 Environment；初始化用 set_state（同上游）。"""
        key = (task_id, int(trial))
        if key not in self.envs:
            env = self._env_factory()  # fresh RetailDB load（深拷贝隔离）
            self.envs[key] = env
            self._init_task_state(env, task_id)
        return self.envs[key]

    def _init_task_state(self, env: Any, task_id: str) -> None:
        """复刻上游 orchestrator.initialize 的环境初始化。

        `orchestrator.py:507-528`：initialization_data /
        initialization_actions / message_history=[]。retail tasks 的
        initial_state 一般为 None（实测 114 条全部为 None），但保持同构。
        """
        task = self.get_task(task_id)
        initial_state = getattr(task, "initial_state", None)
        env.set_state(
            initialization_data=getattr(initial_state, "initialization_data", None),
            initialization_actions=getattr(
                initial_state, "initialization_actions", None
            ),
            message_history=[],
        )

    def get_task(self, task_id: str) -> Any:
        if not hasattr(self, "_tasks"):
            _, _, get_tasks = _import_upstream()
            all_tasks = get_tasks(None)
            self._tasks = {str(t.id): t for t in all_tasks}
        if task_id not in self._tasks:
            raise KeyError(f"未知 task_id: {task_id}（retail tasks 之外不得访问）")
        return self._tasks[task_id]

    # -- MCP 语义 ----------------------------------------------------------

    # tools/call 的路由上下文 schema：optional、不进 required（DSH MCP client
    # 只透传 {name, arguments}，_context 必须在 arguments 里模型可见）。
    CONTEXT_SCHEMA: ClassVar[dict] = {
        "type": "object",
        "properties": {
            "task_id": {"type": "string"},
            "trial": {"type": "integer"},
        },
        "required": ["task_id", "trial"],
        "description": (
            "可选。不传时由进程环境变量 RETAIL_MCP_TASK 提供路由；"
            "不要自行编造 task_id/trial，仅在明确知道目标 (task_id, trial) 时"
            "才传 _context: {task_id: string, trial: integer}"
        ),
    }

    def list_tools(self) -> list[dict]:
        """tools/list：只返回白名单内的 retail 工具 schema。

        每个 inputSchema 增加 optional `_context` 属性（M3-2 Chief 拍板 A②）：
        DSH dsh-mcp-client 只发 {name, arguments}，模型只能把路由信息放进
        arguments._context；schema 里可见它才知道要带。`_context` 不进
        required（B 通道 env 兜底，模型忘带不至于整条仿真报废）。
        """
        env = self._env_factory()
        out = []
        for tool in sorted(env.get_tools(), key=lambda t: t.name):
            schema = dict(tool.params.model_json_schema())
            props = dict(schema.get("properties") or {})
            props["_context"] = dict(self.CONTEXT_SCHEMA)
            schema["properties"] = props
            required = [r for r in (schema.get("required") or []) if r != "_context"]
            schema["required"] = required
            out.append(
                {
                    "name": tool.name,
                    "description": tool._get_description(),
                    "inputSchema": schema,
                    "mutates_state": self._mutates_cache.get(tool.name),
                }
            )
        return out

    def call_tool(
        self,
        name: str,
        arguments: Optional[dict],
        *,
        task_id: str,
        trial: int,
        route_source: str = "unknown",
    ) -> dict:
        """tools/call 的实现。所有失败路径都返回结构化 error，不抛出。"""
        if _is_forbidden_name(name):
            self.denied.append(
                DeniedCall(
                    name=str(name)[:200],
                    reason="forbidden_name: 白名单外/疑似 shell/file 通道",
                    arguments_sha256=hashlib.sha256(
                        json.dumps(arguments or {}, sort_keys=True).encode()
                    ).hexdigest(),
                    at=_now(),
                )
            )
            return {"ok": False, "error": f"tool not allowed: {name!r}"}
        if name not in self.tool_names:
            self.denied.append(
                DeniedCall(
                    name=str(name)[:200],
                    reason="unknown_tool: 不在 retail 白名单",
                    arguments_sha256=hashlib.sha256(
                        json.dumps(arguments or {}, sort_keys=True).encode()
                    ).hexdigest(),
                    at=_now(),
                )
            )
            return {"ok": False, "error": f"unknown tool: {name!r}"}
        ToolCall, _, _ = _import_upstream()
        env = self.env_for(task_id, trial)
        # _context 是路由信使，不是工具参数：进上游前剥掉
        clean_args = {k: v for k, v in dict(arguments or {}).items() if k != "_context"}
        tc = ToolCall(
            id=f"mcp-{self._call_seq}",
            name=name,
            arguments=clean_args,
            requestor="assistant",
        )
        self._call_seq += 1
        resp = env.get_response(tc)  # 唯一执行点；异常已被上游转 error
        ok = not resp.error
        self.calls.append(
            ExecutedCall(
                task_id=task_id,
                trial=int(trial),
                name=name,
                arguments=clean_args,
                ok=ok,
                mutates=self._mutates_cache.get(name, True),
                call_seq=self._call_seq - 1,
                route_source=route_source,
            )
        )
        return {
            "ok": ok,
            "content": resp.content,
            "error": resp.error,
            "mutates_state": self._mutates_cache.get(name),
        }

    # -- 对齐与防双写 ------------------------------------------------------

    def write_count(self, task_id: str, trial: int) -> int:
        """该 (task,trial) 下成功落库的写类调用数（负向测试 ①④ 的口径）。

        与 M3-0b「写操作记录来源」一致：一级 = 写类工具
        （mutates_state=True）的成功调用次数。
        """
        return sum(
            1
            for c in self.calls
            if c.task_id == task_id
            and c.trial == int(trial)
            and c.mutates
            and c.ok
        )

    def db_sha256(self, task_id: str, trial: int) -> str:
        return db_canonical_sha256(self.env_for(task_id, trial).tools.db.model_dump())

    def trace_records(self) -> list[dict]:
        """bridge 侧事件（denied + calls），供 DSH 侧 trace 对齐合并。"""
        return [d.record() for d in self.denied] + [c.record() for c in self.calls]


class BridgeProtocolError(Exception):
    """JSON-RPC 层协议错误（MCP initialize 握手失败等）。"""


def to_call_tool_result(result: Any) -> dict:
    """把 bridge 内部工具结果包装为 MCP 规范 CallToolResult（阻塞 #2 修复）。

    MCP 规范（`@modelcontextprotocol/core/dist/auth-D1CeV_Jr.cjs:787-791` 的
    zod 校验）：`content` 必须是 ContentBlock 数组（text block 为
    `{"type": "text", "text": str}`），`isError?: boolean`。内部形状
    `{"ok", "content"(str), "error", "mutates_state"}` 会被 SDK 拒收
    （Evaluator 实测：`expected array, received string`）。

    * 成功：content=[text block]，isError=false；
    * 失败：错误文本进 text block，isError=true（MCP 层不抛协议错）；
    * `ok`/`error`/`mutates_state` 放 `structuredContent`（DSH 客户端若
      不接受该可选字段，smoke 实测后再决定去留）。
    * 已是 CallToolResult 形状（content 为 list）的输入原样透传。
    """
    if isinstance(result, dict) and isinstance(result.get("content"), list):
        return result
    ok = bool(result.get("ok"))
    text = result.get("content")
    if text in (None, ""):
        text = result.get("error") or ""
    out: dict = {
        "content": [{"type": "text", "text": str(text)}],
        "isError": not ok,
    }
    sc = {
        k: result[k]
        for k in ("ok", "error", "mutates_state")
        if isinstance(result, dict) and k in result
    }
    if sc:
        out["structuredContent"] = sc
    return out


def handle_request(
    bridge: RetailBridge,
    method: str,
    params: dict,
) -> dict:
    """MCP JSON-RPC 分发（与 stdio 循环解耦，便于单测）。

    只注册 MCP 标准方法 + tools/*；其它方法（比如想直调 set_state）一律
    method-not-found —— 负向测试 ③ 的协议级证据：协议里没有逃生通道。
    """
    if method == "initialize":
        return {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "retail-tau2-bridge", "version": "0.1.0"},
        }
    if method == "notifications/initialized":
        return {}  # notification：无响应体，由 stdio 层跳过
    if method == "tools/list":
        return {"tools": bridge.list_tools()}
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        # 路由解析（M3-2 Chief 拍板 A① + B④）：arguments._context >
        # params._context（兼容旧单测）> 进程 env（RETAIL_MCP_TASK，由
        # __main__.py 启动时校验后注入 bridge.env_context）。
        args_ctx = None
        if isinstance(arguments, dict):
            args_ctx = arguments.get("_context")
        params_ctx = params.get("_context")
        ctx = None
        route_source = None
        caller_ctx_present = isinstance(args_ctx, dict) or isinstance(params_ctx, dict)
        if isinstance(args_ctx, dict) and args_ctx.get("task_id") and args_ctx.get("trial") is not None:
            ctx = args_ctx
            route_source = "arguments_context"
        elif isinstance(params_ctx, dict) and (
            params_ctx.get("task_id") and params_ctx.get("trial") is not None
        ):
            ctx = params_ctx
            route_source = "params_context"
        # env 兜底（B）：调用方完全没带 _context 时才用进程级固定路由；
        # 带了残缺 _context（缺 task_id 或 trial）不静默补 env——按缺路由
        # 拒绝，防串任务。
        env_ctx = getattr(bridge, "env_context", None)
        if ctx is None and env_ctx is not None and not caller_ctx_present:
            ctx = env_ctx
            route_source = "env"
        if ctx is None:
            bridge.denied.append(
                DeniedCall(
                    name=str(name)[:200],
                    reason="route_error: 缺 _context.task_id 或 _context.trial",
                    arguments_sha256=hashlib.sha256(
                        json.dumps(arguments or {}, sort_keys=True).encode()
                    ).hexdigest(),
                    at=_now(),
                )
            )
            return {
                "ok": False,
                "error": (
                    "missing task routing: tools/call 需要 _context.task_id 与 _context.trial"
                ),
            }
        # 冲突即拒（B④）：env 与调用方 _context 不一致 → 不静默择一。
        if (
            env_ctx is not None
            and route_source in ("arguments_context", "params_context")
            and (
                str(ctx.get("task_id")) != str(env_ctx.get("task_id"))
                or int(ctx.get("trial")) != int(env_ctx.get("trial"))
            )
        ):
            bridge.denied.append(
                DeniedCall(
                    name=str(name)[:200],
                    reason=(
                        "context_conflict: env 路由与调用方 _context 不一致，拒绝以防串任务"
                    ),
                    arguments_sha256=hashlib.sha256(
                        json.dumps(arguments or {}, sort_keys=True).encode()
                    ).hexdigest(),
                    at=_now(),
                    route_source=route_source,
                )
            )
            return {
                "ok": False,
                "error": (
                    "context conflict: RETAIL_MCP_TASK 与 _context 指向不同 (task,trial)。"
                    f"当前进程路由为 (task_id={env_ctx.get('task_id')!r}, "
                    f"trial={env_ctx.get('trial')!r})。"
                    "请去掉 _context 参数重试，或改用 "
                    f"{{'task_id': {str(env_ctx.get('task_id'))!r}, "
                    f"'trial': {int(env_ctx.get('trial'))}}}"
                ),
            }
        task_id = str(ctx.get("task_id"))
        trial = int(ctx.get("trial"))
        try:
            return bridge.call_tool(
                name, arguments, task_id=task_id, trial=trial, route_source=route_source
            )
        except KeyError as e:
            return {"ok": False, "error": f"route error: {e}"}
    raise BridgeProtocolError(f"method not found: {method!r}")
