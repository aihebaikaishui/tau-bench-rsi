"""db-canon-v1 共享工具（M4 P0 收尾，复核 76 M76-2：防双实现漂移）。

唯一权威实现；`retail_lab.mcp_bridge.server` 从这里 re-export（旧引用不破）。
与 scripts/run_trace.py 的 `_db_canon` 同口径（复核 54-1）。
"""
from __future__ import annotations

from typing import Any

from retail_lab.trace import canonical_json, sha256_canonical


def db_canon(obj: Any) -> Any:
    """db-canon-v1：键排序、浮点 round 6、对象列表按 canonical 字符串排序。"""
    if isinstance(obj, dict):
        return {str(k): db_canon(obj[k]) for k in sorted(obj, key=str)}
    if isinstance(obj, list):
        items = [db_canon(x) for x in obj]
        if all(isinstance(x, dict) for x in items):
            return sorted(items, key=canonical_json)
        return items
    if isinstance(obj, float):
        return round(obj, 6)
    return obj


def db_canonical_sha256(db_dump: Any) -> str:
    """与 scripts/run_trace.py 的 db-canon-v1 同口径（复核 54-1 修正）。"""
    return sha256_canonical(db_canon(db_dump))
