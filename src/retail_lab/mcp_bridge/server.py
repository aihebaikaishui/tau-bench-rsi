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
import os
import time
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


def _safe_key_component(value: str) -> str:
    """状态文件名组件：拒绝路径分隔符/盘符/../空串（防注入路径）。"""
    if not value or len(value) > 128:
        raise ValueError(f"非法状态键组件: {value!r}")
    if any(ch in value for ch in "/\\") or value.strip(". ") != value or ":" in value:
        raise ValueError(f"非法状态键组件: {value!r}（不得含路径分隔符/盘符/../冒号）")
    return value


def _state_env_dir() -> Path:
    """状态目录：RETAIL_MCP_STATE_DIR（默认 <repo>/experiments/m3-5/state/default）。

    Chief 方案 A：DSH 每次调用新起 bridge 子进程，per-(task,trial) 的
    DB 状态必须落盘共享（M3-5 停批缺陷：进程内 self.envs 缓存跨进程
    不共享，写状态每 turn 丢失）。目录由 env 指定，driver 按 run_id
    隔离；trial 作为键组件之一，天然不跨 trial 泄漏。
    """
    raw = os.environ.get("RETAIL_MCP_STATE_DIR", "").strip()
    if raw:
        return Path(raw)
    return (
        Path(__file__).resolve().parents[3] / "experiments" / "m3-5" / "state" / "default"
    )


@dataclass
class _PersistedState:
    """per-(task,trial) 的落盘状态载荷。"""

    task_id: str
    trial: int
    state_seq: int          # 单调递增：每次成功写 +1（首个写 = 1）
    state_sha256: str       # db dump 的 canonical sha256（写盘时计算）
    db: dict                # RetailDB.model_dump()（写盘时快照）


class BridgeStateError(Exception):
    """状态回灌/写盘失败（fail-closed：绝不静默回退 fresh DB）。"""


class BridgeStateMissing(BridgeStateError):
    """M3.1 G4 expected-state：marker=expected 但状态文件缺失。

    禁止静默 fresh；必须显式 reset_task_state 才能重来。
    """


def _state_file_path(state_dir: Path, task_id: str, trial: int) -> Path:
    return Path(state_dir) / f"task-{_safe_key_component(task_id)}-trial-{int(trial)}.json"


def _marker_file_path(state_dir: Path, task_id: str, trial: int) -> Path:
    """M3.1 G4 expected-state 标记文件（与状态文件同目录、同键规则）。"""
    return Path(state_dir) / f"task-{_safe_key_component(task_id)}-trial-{int(trial)}.marker.json"


def _read_marker(state_dir: Path, task_id: str, trial: int) -> Optional[dict]:
    """读 marker；不存在返回 None；损坏抛 BridgeStateError（fail-closed）。"""
    path = _marker_file_path(state_dir, task_id, trial)
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        phase = m.get("phase")
        if phase not in ("fresh", "expected"):
            raise ValueError(f"未知 phase: {phase!r}")
        return m
    except Exception as e:  # noqa: BLE001
        raise BridgeStateError(
            f"marker 文件损坏（task={task_id} trial={trial}）: {type(e).__name__}: {e}"
        ) from e


def _write_marker(
    state_dir: Path, task_id: str, trial: int, phase: str, run_id: str = ""
) -> None:
    """原子写 marker；phase 只允许 fresh/expected。"""
    if phase not in ("fresh", "expected"):
        raise ValueError(f"非法 marker phase: {phase!r}")
    _atomic_write_json(
        _marker_file_path(state_dir, task_id, trial),
        {
            "phase": phase,
            "task_id": str(task_id),
            "trial": int(trial),
            "run_id": run_id,
            "created_at": _now(),
        },
    )


def write_fresh_marker(state_dir: Path, task_id: str, trial: int, run_id: str = "") -> None:
    """G4 driver 显式入口：每个 (task,trial) 首次调用前写 fresh 标记。

    已存在 marker 时抛错（防双入口）；phase=expected 时同样拒绝——
    expected 语义下禁止重新 fresh，必须走 reset_task_state。
    """
    existing = _read_marker(Path(state_dir), task_id, trial)
    if existing is not None:
        raise BridgeStateError(
            f"fresh 标记已存在（task={task_id} trial={trial}，phase="
            f"{existing.get('phase')!r}）；重新开始必须先 reset_task_state"
        )
    _write_marker(Path(state_dir), task_id, trial, "fresh", run_id)


def _lock_file_path(state_dir: Path, task_id: str, trial: int) -> Path:
    return Path(state_dir) / f"task-{_safe_key_component(task_id)}-trial-{int(trial)}.lock"


def _atomic_write_json(path: Path, payload: dict) -> None:
    """tmp + fsync + rename 原子写；不留半文件。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp.{os.getpid()}")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _state_lock(state_dir: Path, task_id: str, trial: int, timeout_s: float = 10.0):
    """per-(task,trial) flock；同键串行化，等待超时抛 BridgeStateError。"""
    import fcntl  # noqa: PLC0415
    import time as _time  # noqa: PLC0415

    lock_path = _lock_file_path(state_dir, task_id, trial)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(lock_path, "w")
    deadline = _time.monotonic() + timeout_s
    while True:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fh
        except OSError:
            if _time.monotonic() >= deadline:
                fh.close()
                raise BridgeStateError(
                    f"状态锁等待超时（{timeout_s}s）: task={task_id} trial={trial}"
                )
            _time.sleep(0.1)


def _load_persisted_state(
    state_dir: Path, task_id: str, trial: int
) -> Optional[_PersistedState]:
    """读状态文件；不存在返回 None；损坏/校验失败抛 BridgeStateError。

    fail-closed（Chief 要求 2）：状态文件存在但 sha 对不上/解析失败，
    必须报错退出，绝不静默当 fresh DB 用。
    """
    path = _state_file_path(state_dir, task_id, trial)
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as f:
            payload = json.load(f)
        ps = _PersistedState(
            task_id=str(payload["task_id"]),
            trial=int(payload["trial"]),
            state_seq=int(payload["state_seq"]),
            state_sha256=str(payload["state_sha256"]),
            db=payload["db"],
        )
    except Exception as e:  # noqa: BLE001
        raise BridgeStateError(
            f"状态文件损坏（task={task_id} trial={trial}）: {type(e).__name__}: {e}"
        ) from e
    actual = sha256_canonical(_db_canon(ps.db))
    if actual != ps.state_sha256:
        raise BridgeStateError(
            f"状态文件 sha 校验失败（task={task_id} trial={trial}）: "
            f"记录 {ps.state_sha256} != 实际 {actual}，拒绝静默回退 fresh DB"
        )
    return ps


def _persist_state(
    state_dir: Path, task_id: str, trial: int, db_dump: dict, state_seq: int
) -> str:
    """成功写调用后原子落盘；返回 state_sha256。"""
    sha = sha256_canonical(_db_canon(db_dump))
    ps = _PersistedState(
        task_id=task_id,
        trial=int(trial),
        state_seq=state_seq,
        state_sha256=sha,
        db=db_dump,
    )
    _atomic_write_json(
        _state_file_path(state_dir, task_id, trial),
        {
            "task_id": ps.task_id,
            "trial": ps.trial,
            "state_seq": ps.state_seq,
            "state_sha256": ps.state_sha256,
            "db": ps.db,
            "at": _now(),
        },
    )
    return sha


def _reset_persisted_state(state_dir: Path, task_id: str, trial: int) -> None:
    """新 (task,trial) 开始：清空该键状态文件（Chief 要求 5）。"""
    path = _state_file_path(state_dir, task_id, trial)
    if path.exists():
        path.unlink()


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
    # 方案 A 落盘审计：最近一次成功 mutating 写后的状态指纹
    state_sha256: Optional[str] = None
    state_seq: Optional[int] = None

    def record(self) -> dict:
        out = {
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
        if self.state_sha256 is not None:
            out["state_sha256"] = self.state_sha256
            out["state_seq"] = self.state_seq
        return out


def _now() -> str:
    from datetime import datetime, timezone  # noqa: PLC0415

    return datetime.now(timezone.utc).isoformat()


def clock_marker(name: str) -> None:
    """M3.1 P1 同钟打点（只读观测，默认关）。

    env RETAIL_MCP_CLOCK_MARKERS 指向标记文件时，追加一行 JSONL：
    {"marker": name, "time_ns": time.time_ns(), "pid": os.getpid()}。
    time_ns 用系统墙钟（与 driver 同钟），供 t2_bridge_start / t3_bridge_ready
    类区间对齐。env 未设置时零行为；写入失败不抛错（观测不得影响业务）。
    """
    path = os.environ.get("RETAIL_MCP_CLOCK_MARKERS", "").strip()
    if not path:
        return
    try:
        with open(path, "a") as f:
            f.write(json.dumps({"marker": name, "time_ns": time.time_ns(),
                                "pid": os.getpid()}) + "\n")
    except OSError:
        pass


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
    # 状态落盘目录（方案 A，M3-5 缺陷修复）：None=进程内缓存旧行为
    # （单测默认），env RETAIL_MCP_STATE_DIR 由 __main__ 注入后跨进程
    # 共享 per-(task,trial) DB。
    state_dir: Optional[Path] = None
    # M3.1 G4 expected-state 状态机开关（默认关 = 正式 150 格路径原行为）：
    # 打开后 env_for/reset/persist 按 marker.phase fresh/expected 六条规则走
    # （docs/M3.1_REWORK_REPORT.md §2.4 I5）。
    expected_state: bool = False
    # 本进程内各 (task,trial) 已见的写序号（落盘文件里的 state_seq 同源）
    _state_seqs: dict = field(default_factory=dict)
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
        """每个 (task,trial) 独立 Environment；初始化用 set_state（同上游）。

        方案 A（M3-5 缺陷修复）：当 state_dir 配置时，若状态文件存在则
        回灌 DB（fail-closed：损坏/校验失败抛 BridgeStateError，绝不静默
        fresh）；否则新建 Environment 并 set_state。每次 mutating 写成功
        后由 call_tool 落盘（见 _persist_after_write）。
        """
        key = (task_id, int(trial))
        if key not in self.envs:
            lock = None
            if self.state_dir is not None:
                lock = _state_lock(self.state_dir, task_id, int(trial))
            try:
                # G4 expected-state（§2.4 规则 2–5）：marker 缺失即拒（driver
                # 必须先写 fresh）；expected+无 state 禁 fresh；fresh+有
                # state 走恢复路径（回灌并补 expected）。
                ps = None
                if self.state_dir is not None:
                    if self.expected_state:
                        marker = _read_marker(self.state_dir, task_id, int(trial))
                        if marker is None:
                            raise BridgeStateError(
                                f"expected-state 模式缺 marker（task={task_id} "
                                f"trial={trial}）：driver 须先 write_fresh_marker"
                            )
                        ps = _load_persisted_state(
                            self.state_dir, task_id, int(trial)
                        )
                        if marker["phase"] == "expected" and ps is None:
                            raise BridgeStateMissing(
                                f"expected 但状态缺失（task={task_id} "
                                f"trial={trial}）：禁 fresh，需显式 reset_task_state"
                            )
                        if marker["phase"] == "fresh" and ps is not None:
                            # 崩溃恢复路径 5b：state 已落盘、marker 未及改写
                            _write_marker(
                                self.state_dir, task_id, int(trial), "expected",
                                marker.get("run_id", ""),
                            )
                    else:
                        ps = _load_persisted_state(
                            self.state_dir, task_id, int(trial)
                        )
                if ps is not None:
                    _, get_environment, _ = _import_upstream()
                    from tau2.domains.retail.data_model import RetailDB  # noqa: PLC0415

                    db = RetailDB.model_validate(ps.db)
                    # get_environment(db=…) 会 model_copy(deep=True)，语义同上游
                    env = get_environment(db=db)
                    self.envs[key] = env
                    self._state_seqs[key] = ps.state_seq
                else:
                    env = self._env_factory()  # fresh RetailDB load（深拷贝隔离）
                    self.envs[key] = env
                    self._init_task_state(env, task_id)
                    self._state_seqs[key] = 0
            finally:
                if lock is not None:
                    lock.close()
        return self.envs[key]

    def _persist_after_write(self, task_id: str, trial: int) -> None:
        """mutating 写成功后原子落盘（Chief 要求 3）。只写调用不触发。"""
        if self.state_dir is None:
            return
        key = (task_id, int(trial))
        lock = _state_lock(self.state_dir, task_id, int(trial))
        try:
            env = self.envs[key]
            db_dump = env.tools.db.model_dump()
            seq = self._state_seqs.get(key, 0) + 1
            sha = _persist_state(self.state_dir, task_id, int(trial), db_dump, seq)
            self._state_seqs[key] = seq
            # G4 规则 2：首次成功写后 marker.phase → expected（幂等）
            if self.expected_state:
                m = _read_marker(self.state_dir, task_id, int(trial))
                if m is not None and m["phase"] != "expected":
                    _write_marker(
                        self.state_dir, task_id, int(trial), "expected",
                        m.get("run_id", ""),
                    )
            # 附到最近一条已执行调用记录（供 trace 审计）
            for c in reversed(self.calls):
                if (
                    c.task_id == task_id
                    and c.trial == int(trial)
                    and c.mutates
                    and c.ok
                    and c.state_sha256 is None
                ):
                    c.state_sha256 = sha
                    c.state_seq = seq
                    break
        finally:
            lock.close()

    def reset_task_state(self, task_id: str, trial: int, run_id: str = "") -> None:
        """新 (task,trial) 开始：清进程缓存 + 删状态文件（Chief 要求 5）。

        G4 规则 6：expected-state 模式下同时删 marker 并重建 fresh 标记
        （跨 trial 不共享）；默认模式下不写 marker，行为与正式 150 格一致。
        run_id 可选，写入重建的 fresh marker 供审计（G4 复核 70 R3）。
        """
        key = (task_id, int(trial))
        self.envs.pop(key, None)
        self._state_seqs.pop(key, None)
        if self.state_dir is not None:
            _reset_persisted_state(self.state_dir, task_id, int(trial))
            if self.expected_state:
                mp = _marker_file_path(self.state_dir, task_id, int(trial))
                if mp.exists():
                    mp.unlink()
                _write_marker(self.state_dir, task_id, int(trial), "fresh",
                              run_id=run_id)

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
        # 方案 A（M3-5 缺陷修复）：mutating 写成功 → 原子落盘，
        # 下一个 bridge 进程回灌可见。只读调用不写盘。
        if ok and self._mutates_cache.get(name):
            self._persist_after_write(task_id, trial)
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
