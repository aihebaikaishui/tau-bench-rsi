#!/usr/bin/env python
"""零成本测试：db_sha256 重算口径与 bridge/run_trace 的 db_canonical_sha256 一致。

给定假 state dump（构造 dict），canonical sha 必须与直接调
retail_lab.mcp_bridge.server.db_canonical_sha256 相同；重建轨迹的
rebuild_trajectory 在无 tool/call 记录时退化为 [首条 assistant 消息]。
不调真实模型、不花一分钱。
"""

from __future__ import annotations

import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src"))
sys.path.insert(0, os.path.join(REPO, "upstream", "tau2-bench", "src"))

from recompute_db_sha import rebuild_trajectory  # noqa: E402
from retail_lab.mcp_bridge.server import db_canonical_sha256  # noqa: E402


def test_canonical_sha_deterministic():
    dump = {"users": {"u1": {"email": "a@b.c"}}, "orders": {}}
    s1 = db_canonical_sha256(dump)
    s2 = db_canonical_sha256(dump)
    assert s1 == s2 and len(s1) == 64
    # 键序无关
    dump2 = {"orders": {}, "users": {"u1": {"email": "a@b.c"}}}
    assert db_canonical_sha256(dump2) == s1
    print("PASS canonical_sha: deterministic & key-order independent:", s1[:12], "…")


def test_fresh_env_sha_matches_run_trace_init():
    # fresh retail env 的 db sha 必须等于 smoke/run_trace 的初始 sha 373f120d…
    from tau2.domains.retail.environment import get_environment
    e = get_environment()
    sha = db_canonical_sha256(e.tools.db.model_dump())
    assert sha == "373f120dd8c7e1e306c213b66da17924a7032244650e2df30f3b50719a8a6ed0"
    print("PASS fresh_env_sha: == 373f120dd8c7…（与 bridge/run_trace 初始口径一致）")


def test_rebuild_trajectory_empty():
    traj, n = rebuild_trajectory([])
    assert n == 0
    assert traj[0].content == "Hi! How can I help you today?"
    print("PASS rebuild_trajectory: empty session → [first assistant message], 0 pairs")


def test_rebuild_trajectory_one_pair():
    recs = [
        {"type": "tool/call", "data": {"callId": "c1", "name": "mcp__retail__get_order",
                                       "arguments": '{"order_id": "#W1"}'}},
        {"type": "tool/result", "data": {"message": {
            "role": "tool", "toolCallId": "c1",
            "content": [{"type": "text", "text": "ok"}], "isError": False}}},
    ]
    traj, n = rebuild_trajectory(recs)
    assert n == 1
    assert traj[1].tool_calls[0].name == "get_order"  # mcp__retail__ 前缀已剥
    assert traj[1].tool_calls[0].arguments == {"order_id": "#W1"}
    assert traj[2].content == "ok" and traj[2].error is False
    print("PASS rebuild_trajectory: 1 pair, prefix stripped, args parsed")


if __name__ == "__main__":
    test_canonical_sha_deterministic()
    test_fresh_env_sha_matches_run_trace_init()
    test_rebuild_trajectory_empty()
    test_rebuild_trajectory_one_pair()
    print("\nALL RECOMPUTE TESTS PASSED（零付费，无模型调用）")
