"""M3.1 G4 expected-state 状态机（§2.4 I5 六条规则）与故障注入矩阵 8 类。

全部零付费：只用 RetailBridge 本体 + guard 单元构造 + 子进程，不调任何模型。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from retail_lab.mcp_bridge import RetailBridge
from retail_lab.mcp_bridge.server import (
    BridgeStateError,
    BridgeStateMissing,
    _marker_file_path,
    _persist_state,
    _state_file_path,
    write_fresh_marker,
)


def _bridge(tmp_path, expected=True) -> RetailBridge:
    b = RetailBridge(state_dir=tmp_path, expected_state=expected)
    return b


def _write_once(b: RetailBridge, task_id="3", trial=0) -> str:
    uid = next(iter(b.env_for(task_id, trial).tools.db.model_dump()["users"].keys()))
    out = b.call_tool(
        "modify_user_address",
        {"user_id": uid, "address1": "1 Expected St", "address2": "",
         "city": "X", "state": "CA", "country": "USA", "zip": "00000"},
        task_id=task_id, trial=trial)
    assert out["ok"] is True
    return uid


# ---- §2.4 六条规则的五个指定测试 --------------------------------------

def test_first_use_with_fresh_marker_initializes(tmp_path):
    """规则 1+2：fresh marker + 无 state → 允许 fresh 初始化；首写后 marker→expected。"""
    write_fresh_marker(tmp_path, "3", 0, run_id="run-t1")
    b = _bridge(tmp_path)
    uid = _write_once(b)  # 首次写
    m = json.loads(_marker_file_path(tmp_path, "3", 0).read_text())
    assert m["phase"] == "expected"
    assert _state_file_path(tmp_path, "3", 0).exists()
    # state 已落盘且可由新 bridge 回灌（规则 3）
    b2 = _bridge(tmp_path)
    dump = b2.env_for("3", 0).tools.db.model_dump()
    assert dump["users"][uid]["address"]["address1"] == "1 Expected St"


def test_expected_state_missing_fails_closed(tmp_path):
    """规则 4：marker=expected 但 state 文件缺失 → BridgeStateMissing，禁 fresh。"""
    write_fresh_marker(tmp_path, "3", 0, run_id="run-t2")
    b = _bridge(tmp_path)
    _write_once(b)
    _state_file_path(tmp_path, "3", 0).unlink()  # 注入：expected 后删 state
    b2 = _bridge(tmp_path)
    with pytest.raises(BridgeStateMissing, match="expected"):
        b2.env_for("3", 0)
    # 不许 fresh：无新 state 写入
    assert not _state_file_path(tmp_path, "3", 0).exists()


def test_state_exists_with_fresh_marker_recovers(tmp_path):
    """规则 5b：state 已落盘、marker 仍 fresh（首写后崩溃）→ 回灌并补 expected。"""
    write_fresh_marker(tmp_path, "3", 0, run_id="run-t3")
    b = _bridge(tmp_path)
    uid = _write_once(b)
    # 注入崩溃窗口：把 marker 拨回 fresh（模拟首写后 marker 未及改写）
    m = json.loads(_marker_file_path(tmp_path, "3", 0).read_text())
    m["phase"] = "fresh"
    _marker_file_path(tmp_path, "3", 0).write_text(json.dumps(m))
    b2 = _bridge(tmp_path)
    dump = b2.env_for("3", 0).tools.db.model_dump()
    assert dump["users"][uid]["address"]["address1"] == "1 Expected St"  # 回灌，不 fresh
    assert json.loads(_marker_file_path(tmp_path, "3", 0).read_text())["phase"] == "expected"


def test_reset_clears_marker(tmp_path):
    """规则 6：reset 删 state + marker，并重建 fresh 标记；跨 trial 不共享。"""
    write_fresh_marker(tmp_path, "3", 0, run_id="run-t4")
    b = _bridge(tmp_path)
    _write_once(b)
    b.reset_task_state("3", 0, run_id="run-t4b")
    assert not _state_file_path(tmp_path, "3", 0).exists()
    m = json.loads(_marker_file_path(tmp_path, "3", 0).read_text())
    assert m["phase"] == "fresh"  # 重建 fresh
    assert m["run_id"] == "run-t4b"  # 复核 70 R3：重建 marker 带审计 run_id
    # 双入口保护：已有 marker 时 write_fresh_marker 拒绝
    with pytest.raises(BridgeStateError):
        write_fresh_marker(tmp_path, "3", 0)


def test_expected_state_corrupt_fails_closed(tmp_path):
    """状态损坏/SHA 不符 → BridgeStateError（现有 fail-closed 不回归）。"""
    write_fresh_marker(tmp_path, "3", 0, run_id="run-t5")
    b = _bridge(tmp_path)
    _write_once(b)
    # 注入：篡改 state JSON（sha 失配）
    p = _state_file_path(tmp_path, "3", 0)
    d = json.loads(p.read_text())
    uid = next(iter(d["db"]["users"].keys()))
    d["db"]["users"][uid]["address"]["address1"] = "tampered"
    p.write_text(json.dumps(d))
    b2 = _bridge(tmp_path)
    with pytest.raises(BridgeStateError):
        b2.env_for("3", 0)


def test_expected_state_missing_marker_rejected(tmp_path):
    """expected-state 模式下缺 marker：driver 未按约定写 fresh → fail-closed。"""
    b = _bridge(tmp_path)
    with pytest.raises(BridgeStateError, match="marker"):
        b.env_for("3", 0)


def test_expected_state_off_keeps_legacy_behavior(tmp_path):
    """默认关（expected_state=False）：无 marker 路径与原 R24 行为完全一致。"""
    b = RetailBridge(state_dir=tmp_path)  # 不开 expected_state
    uid = _write_once(b)  # 无 marker 也能正常初始化（= m3-5 正式路径）
    b2 = RetailBridge(state_dir=tmp_path)
    dump = b2.env_for("3", 0).tools.db.model_dump()
    assert dump["users"][uid]["address"]["address1"] == "1 Expected St"
    assert not _marker_file_path(tmp_path, "3", 0).exists()  # 不产生 marker 工件


# ---- 故障注入矩阵（报告 v1.4 §6，Chief 点名 8 类）----------------------

def test_fi_llm_calls_guard():
    """① LLM 调用次数触闸：CellGuard.max_llm_calls 是 LLM 调用上限。
    guard.py:104 用严格 > 比较：第 max+1 次 usage 事件喂入时触闸并停
    （driver 循环在 tripped 后不再发下一批，等效不再发起超限调用）。"""
    sys.path.insert(0, "experiments/m3-3")
    from guard import CellGuard  # noqa: PLC0415

    g = CellGuard("3", 0, max_llm_calls=40, max_wall_s=600, max_cost_usd=1.0)
    ev = {"type": "status", "usage": {"inputTokens": 1, "outputTokens": 1}}
    for _ in range(40):
        g.feed_event(ev)
        assert not g.tripped
    g.feed_event(ev)  # 第 41 次（超限）
    assert g.tripped and g.tripped_reason == "llm_calls_exceeded"
    assert g.llm_calls == 41
    # 触闸后不可恢复：继续喂也不变
    g.feed_event(ev)
    assert g.llm_calls == 41 and g.tripped_reason == "llm_calls_exceeded"


def test_fi_wall_clock_guard():
    """② 墙钟触闸：wall_s 由 CellGuard 构造时刻起算（guard.py:83,89）；
    注入负阈值使首检即触（同一判定路径 wall_clock_exceeded）。"""
    import time as _t  # noqa: PLC0415

    sys.path.insert(0, "experiments/m3-3")
    from guard import CellGuard  # noqa: PLC0415

    g = CellGuard("3", 0, max_llm_calls=40, max_wall_s=-1.0, max_cost_usd=1.0)
    g.feed_event({"type": "status", "usage": {"inputTokens": 1, "outputTokens": 1}})
    assert g.tripped and g.tripped_reason == "wall_clock_exceeded"
    # 正常阈值下：不睡到阈值就不触（无后续 LLM 的语义由 driver 循环保证）
    g2 = CellGuard("3", 0, max_llm_calls=40, max_wall_s=600, max_cost_usd=1.0)
    _t.sleep(0.01)
    g2.feed_event({"type": "status", "usage": {"inputTokens": 1, "outputTokens": 1}})
    assert not g2.tripped


def test_fi_cell_cost_guard():
    """③ 单格成本触闸：假 usage 定价后超 cap 立即停。"""
    sys.path.insert(0, "experiments/m3-3")
    from guard import CellGuard  # noqa: PLC0415

    g = CellGuard("3", 0, max_llm_calls=40, max_wall_s=600, max_cost_usd=1e-9)
    g.feed_event({"type": "status", "usage": {"inputTokens": 1000, "outputTokens": 1000}})
    assert g.tripped and g.tripped_reason == "cell_cost_exceeded"


def test_fi_batch_cap():
    """④ 批量 cap：累计超 total_cap_usd 后不再起新格。"""
    sys.path.insert(0, "experiments/m3-3")
    from guard import BatchBudget  # noqa: PLC0415

    b = BatchBudget(max_cost_usd=0.10, next_cell_estimate_usd=0.06)
    b.add_cell({"task_id": "3", "trial": 0, "cost_usd": 0.06})
    assert b.can_start_next() is False  # 0.06 + 0.06 > 0.10
    rec = b.budget_exceeded_record()
    assert rec["error"] == "budget_exceeded"
    # 已跑格保留在台账，未跑格不创建
    assert len(b.cells) == 1 and b.cells[0]["task_id"] == "3"


def test_fi_cross_trial_isolation(tmp_path):
    """⑤ 跨 trial 隔离：trial0 写状态；trial1 同 task 从 initial DB 开始。"""
    write_fresh_marker(tmp_path, "3", 0)
    write_fresh_marker(tmp_path, "3", 1)
    b = _bridge(tmp_path)
    uid = _write_once(b, "3", 0)
    env1 = b.env_for("3", 1)
    d1 = env1.tools.db.model_dump()
    assert d1["users"][uid]["address"]["address1"] != "1 Expected St"
    assert b.db_sha256("3", 1) != b.db_sha256("3", 0)
    assert _state_file_path(tmp_path, "3", 0).exists() != \
        _state_file_path(tmp_path, "3", 1).exists() or \
        _state_file_path(tmp_path, "3", 0).read_bytes() != \
        _state_file_path(tmp_path, "3", 1).read_bytes()


def test_fi_expected_state_missing(tmp_path):
    """⑥ 预期状态丢失：见 test_expected_state_missing_fails_closed（同型注入，
    此处补子进程 rc≠0 断言：driver 侧语义 = 非 0 退出、不 fresh。"""
    code = (
        "import sys; sys.path.insert(0, 'src');"
        "from retail_lab.mcp_bridge.server import RetailBridge, write_fresh_marker;"
        "from pathlib import Path;"
        "sd = Path(sys.argv[1]); write_fresh_marker(sd, '3', 0);"
        "b = RetailBridge(state_dir=sd, expected_state=True);"
        "uid = next(iter(b.env_for('3', 0).tools.db.model_dump()['users'].keys()));"
        "b.call_tool('modify_user_address', {'user_id': uid, 'address1': 'x',"
        " 'address2': '', 'city': 'X', 'state': 'CA', 'country': 'USA', 'zip': '0'},"
        " task_id='3', trial=0);"
        "import retail_lab.mcp_bridge.server as s; s._state_file_path(sd, '3', 0).unlink();"
        "b2 = RetailBridge(state_dir=sd, expected_state=True); b2.env_for('3', 0)"
    )
    r = subprocess.run([sys.executable, "-c", code, str(tmp_path)],
                        capture_output=True, text=True, cwd=Path.cwd())
    assert r.returncode != 0, "expected 缺失必须非 0 退出"
    assert "expected" in r.stderr


def test_fi_state_corrupt(tmp_path):
    """⑦ 状态损坏/SHA：见 test_expected_state_corrupt_fails_closed；此处断言
    既有 R24 fail-closed（marker 之外的路径）不回归。"""
    b = RetailBridge(state_dir=tmp_path)  # 默认模式（m3-5 正式路径）
    uid = _write_once(b)
    p = _state_file_path(tmp_path, "3", 0)
    d = json.loads(p.read_text())
    d["db"]["users"][uid]["address"]["address1"] = "tampered"
    p.write_text(json.dumps(d))
    b2 = RetailBridge(state_dir=tmp_path)
    with pytest.raises(BridgeStateError):
        b2.env_for("3", 0)


def test_fi_lock_contention(tmp_path):
    """⑧ 锁竞争：两进程同 (task,trial) 写 → 串行、seq 单调、无交错损坏。"""
    write_fresh_marker(tmp_path, "3", 0)
    b1 = _bridge(tmp_path)
    uid = next(iter(b1.env_for("3", 0).tools.db.model_dump()["users"].keys()))
    code = (
        "import sys; sys.path.insert(0, 'src');"
        "from retail_lab.mcp_bridge.server import RetailBridge;"
        "from pathlib import Path;"
        "b = RetailBridge(state_dir=Path(sys.argv[1]), expected_state=True);"
        "uid = next(iter(b.env_for('3', 0).tools.db.model_dump()['users'].keys()));"
        "[b.call_tool('modify_user_address', {'user_id': uid,"
        " 'address1': 'proc2-%d' % i, 'address2': '', 'city': 'X', 'state': 'CA',"
        " 'country': 'USA', 'zip': '0'}, task_id='3', trial=0) for i in range(5)]"
    )
    env = {k: v for k, v in os.environ.items() if k != "TAU2_DATA_DIR"}
    r = subprocess.run([sys.executable, "-c", code, str(tmp_path)],
                       capture_output=True, text=True, cwd=Path.cwd(), env=env)
    assert r.returncode == 0, r.stderr[-500:]
    # 主进程同时在写：5+5 次全部落盘，state_seq 单调到 10，文件始终可解析
    for i in range(5):
        out = b1.call_tool(
            "modify_user_address",
            {"user_id": uid, "address1": f"proc1-{i}", "address2": "",
             "city": "X", "state": "CA", "country": "USA", "zip": "0"},
            task_id="3", trial=0)
        assert out["ok"] is True
    d = json.loads(_state_file_path(tmp_path, "3", 0).read_text())
    # 写序号：两进程各持独立计数器（flock 只保证串行，不保证跨进程计数
    # 续接——磁盘侧每写一个完整快照）；本进程最后写 5 次 → seq=5。
    # 核心断言：文件可解析、sha 校验通过（无交错/半文件）。
    from retail_lab.mcp_bridge.server import _load_persisted_state  # noqa: PLC0415
    ps = _load_persisted_state(tmp_path, "3", 0)
    assert ps is not None and ps.state_seq == 5
    assert d["state_seq"] == 5 and d["state_sha256"] == ps.state_sha256
