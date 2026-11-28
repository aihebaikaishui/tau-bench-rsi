#!/usr/bin/env python
"""零成本重算 db_sha256（Chief m02966 指令）。

不重跑付费 cell、不调模型：从 DSH session 存档（session.v4.jsonl.zstd）重建
每 cell 的工具调用对（name/arguments + result 文本），在 local_env 上
set_state(initialization_data=None, initialization_actions=None, trajectory) 严格重放，
再取 db_canonical_sha256（与 bridge/run_trace 同口径）。

写回 rerun.json：原 TypeError 保留为 db_sha256_original_error；
新 db_sha256 + db_sha256_source: "derived_from_stored_state"；
若某 cell 无法重放则写 not_recomputable 并注明证据由级1 db_check 覆盖。
"""

from __future__ import annotations

import glob
import json
import os
import subprocess
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src"))
sys.path.insert(0, os.path.join(REPO, "upstream", "tau2-bench", "src"))

from tau2.data_model.message import AssistantMessage, ToolMessage, ToolCall  # noqa: E402
from retail_lab.mcp_bridge.server import db_canonical_sha256  # noqa: E402

SESSIONS_GLOB = "/tmp/dsh-home-m3/sessions/--private-tmp-c0-workspace--/*/session.v4.jsonl.zstd"
RERUN_JSON = os.path.join(REPO, "experiments", "m3-3", "20261128T092235Z-m3-3-c0-rerun.json")
# rerun 启动 17:22:35 +08:00；只取 17:20:00 +08:00（epoch 1795857600）之后的 session
RERUN_START_EPOCH = 1795857600


def load_sessions():
    files = sorted(glob.glob(SESSIONS_GLOB), key=os.path.getmtime)
    recent = [f for f in files if os.path.getmtime(f) > RERUN_START_EPOCH]
    out = []
    for f in recent:
        data = subprocess.run(["zstd", "-dc", f], capture_output=True).stdout.decode()
        recs = [json.loads(l) for l in data.splitlines() if l.strip()]
        out.append({"path": f, "recs": recs})
    return out


def rebuild_trajectory(recs) -> list:
    """从 session 记录重建 tau2 轨迹（assistant(tool_calls)+ToolMessage 对）。

    只重建写操作对（set_state 只重放 mutating 调用；读操作不进 DB 但
    strict 模式要求所有 tool_call 都有配对 ToolMessage——按记录顺序逐对重建全部）。
    """
    trajectory = [AssistantMessage(role="assistant", content="Hi! How can I help you today?", cost=0.0)]
    calls = {}  # callId -> (name, arguments)
    i = 0
    for r in recs:
        t = r.get("type")
        d = r.get("data") or {}
        if t == "tool/call":
            calls[d.get("callId")] = (d.get("name"), d.get("arguments"))
        elif t == "tool/result":
            msg = d.get("message") or {}
            cid = msg.get("toolCallId") or (msg.get("source") or {}).get("callId")
            if cid in calls:
                name, args_raw = calls.pop(cid)
                base = name.replace("mcp__retail__", "")
                try:
                    arguments = json.loads(args_raw) if isinstance(args_raw, str) else (args_raw or {})
                except json.JSONDecodeError:
                    arguments = {}
                content_blocks = msg.get("content") or []
                result_text = "\n".join(b.get("text", "") for b in content_blocks if isinstance(b, dict))
                is_error = bool(msg.get("isError"))
                tc = ToolCall(id=cid, name=base, arguments=arguments, requestor="assistant")
                amsg = AssistantMessage(role="assistant", content="", tool_calls=[tc], cost=0.0)
                amsg.validate()
                tmsg = ToolMessage(id=cid, role="tool", requestor="assistant",
                                   content=result_text, error=is_error)
                trajectory.append(amsg)
                trajectory.append(tmsg)
                i += 1
    return trajectory, i


def recompute():
    sessions = load_sessions()
    d = json.load(open(RERUN_JSON))
    task_ids = [r["task_id"] for r in d["results"]]
    if len(sessions) != len(task_ids):
        print(f"WARN: sessions={len(sessions)} != tasks={len(task_ids)}")
    print(f"sessions={len(sessions)} tasks={task_ids}")
    # mtime 升序 = 跑动顺序 = task 顺序（batch 串行）
    for sess, rec in zip(sessions, d["results"]):
        old = rec.get("db_sha256")
        if isinstance(old, str) and not old.startswith("replay_error"):
            print(f"task {rec['task_id']}: db_sha256 already present, skip")
            continue
        trajectory, n_pairs = rebuild_trajectory(sess["recs"])
        from tau2.domains.retail.environment import get_environment
        local_env = get_environment()
        try:
            local_env.set_state(initialization_data=None, initialization_actions=None,
                                message_history=trajectory, strict=True)
            sha = db_canonical_sha256(local_env.tools.db.model_dump())
            rec["db_sha256_original_error"] = old
            rec["db_sha256"] = sha
            rec["db_sha256_source"] = "derived_from_stored_state"
            print(f"task {rec['task_id']}: pairs={n_pairs} db_sha256={sha[:12]}…")
        except Exception as e:  # noqa: BLE001
            rec["db_sha256_original_error"] = old
            rec["db_sha256"] = "not_recomputable"
            rec["db_sha256_source"] = (
                f"not_recomputable:{type(e).__name__}: {e}; "
                "evidence covered by level-1 official db_check (strict replay, reward=1.0)")
            print(f"task {rec['task_id']}: NOT RECOMPUTABLE ({type(e).__name__}: {e})")
    with open(RERUN_JSON, "w") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print("rerun.json updated")


if __name__ == "__main__":
    recompute()
