"""M3-1：τ² Retail 环境经 MCP 暴露给 DSH 的 bridge（Dev Owner）。

ADR-0020 方案 A：DSH 拥有完整 loop 与工具执行，τ² retail environment 经
MCP 暴露为工具，DB 只在 τ² environment 侧执行一次。本包只做：

* MCP 服务器（stdio JSON-RPC）：把 `tau2` retail 工具映射为 MCP tools；
* per-task DB 路由：每个 (task, trial) 一个独立 `Environment` 实例（
  `get_environment()` 每次调用都深拷贝 DB，`retail/environment.py:18-30`），
  server 内按 task_id 路由，杜绝跨任务串写；
* 白名单与隔离：只暴露 retail 工具；任何非工具名（读 `data/`、shell、
  file 路径、环境方法直调）一律拒绝并留结构化证据（ADR-0020 负向测试
  ②③）；
* 双写防线：非 mutating 或被拒的调用不产生 DB 写；`db_sha256` 可让上层
  对齐 DSH trace 与 τ² 侧写操作计数（负向测试 ①④）。

本包不修改上游 τ² 文件、不读 task 金标/reward（隔离纪律）。
"""

from .server import (
    BridgeProtocolError,
    DeniedCall,
    ExecutedCall,
    RetailBridge,
    db_canonical_sha256,
    handle_request,
    to_call_tool_result,
)
from .__main__ import make_bridge, parse_env_task

__all__ = [
    "RetailBridge",
    "BridgeProtocolError",
    "DeniedCall",
    "ExecutedCall",
    "db_canonical_sha256",
    "handle_request",
    "to_call_tool_result",
    "make_bridge",
    "parse_env_task",
]
