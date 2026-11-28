#!/usr/bin/env python
"""M3-5 修复后门禁 a：零成本跨进程写连续性测试（不跑任何付费格）。

等 Dev 方案 A 交付、Reviewer 0 BLOCKER 后执行。三步：
1. 两个独立 RetailBridge 进程（子进程级隔离）：A 写 → B 读回可见；
2. 同 (task,trial) 写→读→写链路 DB sha 正确（单调 state_seq、sha 随写变化）；
3. 双前缀归一化：错误文本从会话流角度与 τ² 单前缀一致（单元级已验，此处跑 run_group 内函数确认 wiring）。

用法：.venv/bin/python experiments/m3-5/gate_continuity.py
退出码 0 = 全过；非 0 = 门禁失败（不得放 C 组）。
"""
import json
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "src"))
sys.path.insert(0, os.path.join(REPO, "experiments", "m3-4"))

from retail_lab.mcp_bridge.server import RetailBridge, db_canonical_sha256  # noqa: E402

FAILURES = []


def check(name: str, cond: bool, detail: str = ""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}{(' — ' + detail) if detail else ''}")
    if not cond:
        FAILURES.append(name)


# ── 步骤 1/2：真实子进程隔离（不是同进程再实例化）───────────────────────────
CHILD = r'''
import json, os, sys
sys.path.insert(0, os.environ["REPO_SRC"])
from retail_lab.mcp_bridge.server import RetailBridge, db_canonical_sha256
b = RetailBridge(state_dir=os.environ["STATE_DIR"])
out = json.loads(sys.stdin.read())
if out["op"] == "write":
    r = b.call_tool("modify_user_address", out["args"], task_id=out["task_id"], trial=out["trial"])
elif out["op"] == "read":
    r = b.call_tool("get_user_details", {"user_id": out["user_id"]}, task_id=out["task_id"], trial=out["trial"])
else:
    raise SystemExit("bad op")
env = b.env_for(out["task_id"], out["trial"])
print(json.dumps({"r": r, "sha": db_canonical_sha256(env.tools.db.model_dump())}))
'''


def child(op: str, **kw) -> dict:
    env = dict(os.environ)
    env["REPO_SRC"] = os.path.join(REPO, "src")
    env["STATE_DIR"] = kw.pop("state_dir")
    p = subprocess.run([sys.executable, "-c", CHILD], input=json.dumps({"op": op, **kw}),
                       capture_output=True, text=True, env=env, timeout=60)
    if p.returncode != 0:
        raise RuntimeError(f"child failed: {p.stderr[-300:]}")
    return json.loads(p.stdout)


with tempfile.TemporaryDirectory() as sd:
    # 固定一个已知用户：从 env 初始化后取首个 user
    probe = RetailBridge(state_dir=sd)
    env0 = probe.env_for("3", 0)
    users = env0.tools.db.model_dump()["users"]
    uid = next(iter(users))
    addr = users[uid]["address"]["address1"]
    base = {"user_id": uid, "address1": addr, "address2": "Suite 465",
            "city": "San Jose", "state": "CA", "country": "USA", "zip": "95111"}

    # 子进程 A：写
    ra = child("write", state_dir=sd, task_id="3", trial=0, args={**base, "address1": "1 Gate St"})
    check("1a 子进程A写 ok=True", ra["r"]["ok"] is True)
    sha_a = ra["sha"]

    # 子进程 B（独立进程，仅靠状态文件回灌）：读回
    rb = child("read", state_dir=sd, task_id="3", trial=0, user_id=uid)
    b1 = rb["r"]["content"]
    import json as _j
    try:
        det = _j.loads(b1) if isinstance(b1, str) else b1
        seen = det["address"]["address1"] if isinstance(det, dict) else None
    except Exception:
        seen = None
    check("1b 子进程B读回可见（写状态跨进程持久）", seen == "1 Gate St",
          f"seen={seen!r}")
    check("2a B 的 DB sha 与 A 写后一致", rb["sha"] == sha_a)

    # 子进程 C：再写一次 → sha 变化、读回新值
    rc = child("write", state_dir=sd, task_id="3", trial=0, args={**base, "address1": "2 Gate St"})
    check("2b 子进程C二次写 ok=True", rc["r"]["ok"] is True)
    check("2c 二次写后 sha 变化（状态在演进）", rc["sha"] != sha_a)
    rd2 = child("read", state_dir=sd, task_id="3", trial=0, user_id=uid)
    try:
        det2 = _j.loads(rd2["r"]["content"]) if isinstance(rd2["r"]["content"], str) else rd2["r"]["content"]
        seen2 = det2["address"]["address1"] if isinstance(det2, dict) else None
    except Exception:
        seen2 = None
    check("2d 第四个进程读回第二次写", seen2 == "2 Gate St", f"seen2={seen2!r}")

# ── 步骤 3：trial 隔离（状态不跨 trial 泄漏）────────────────────────────
with tempfile.TemporaryDirectory() as sd:
    probe = RetailBridge(state_dir=sd)
    env0 = probe.env_for("4", 0)
    users = env0.tools.db.model_dump()["users"]
    uid = next(iter(users))
    addr = users[uid]["address"]["address1"]
    base = {"user_id": uid, "address1": addr, "address2": "Suite 465",
            "city": "San Jose", "state": "CA", "country": "USA", "zip": "95111"}
    ra = child("write", state_dir=sd, task_id="4", trial=0, args={**base, "address1": "Trial0 St"})
    rb0 = child("read", state_dir=sd, task_id="4", trial=1, user_id=uid)  # 不同 trial
    try:
        d = _j.loads(rb0["r"]["content"]) if isinstance(rb0["r"]["content"], str) else rb0["r"]["content"]
        seen = d["address"]["address1"] if isinstance(d, dict) else None
    except Exception:
        seen = None
    check("3a trial1 不见 trial0 的写（隔离）", seen == addr, f"seen={seen!r} expected original={addr!r}")

# ── 步骤 4：双前缀归一化 wiring（同 run_group 生产路径）────────────────────
sys.path.insert(0, os.path.join(REPO, "experiments", "m3-5"))
src = open(os.path.join(REPO, "experiments", "m3-5", "run_group.py")).read()
ns = {}
seg = src[src.index("_DSH_ERR_PREFIX"):src.index("RUN_ID =")]
exec(seg, ns)
norm = ns["_normalize_error_text"]
got = norm("Error: Error: Non-delivered order cannot be returned")
check("4a 归一化：双前缀剥一层", got[0] == "Error: Non-delivered order cannot be returned", repr(got[0]))
check("4b 归一化：raw 保留", got[1] == "Error: Error: Non-delivered order cannot be returned")

print()
if FAILURES:
    print(f"门禁失败：{len(FAILURES)} 项 → {FAILURES}")
    sys.exit(1)
print("门禁全过：跨进程写连续性 + trial 隔离 + 归一化 wiring OK")
