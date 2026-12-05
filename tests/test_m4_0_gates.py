"""M4-0 门禁测试：run 级文件隔离 + v1/v2 联合完整性 + 污染样本排除。

零付费：全部合成数据/真实 P4 本地产物。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from check_trace_completeness import (  # noqa: E402
    check_joint_cell,
    joint_main,
    load_exclusions,
)


def _v1_cell():
    return [
        {"record_kind": "message", "task_id": "3", "trial": 0, "turn_idx": 0,
         "role": "user", "actor": "user_simulator", "content": "hello",
         "usage": {"prompt_tokens": 4}, "tool_calls": None, "cost_usd": 0.0},
        {"record_kind": "message", "task_id": "3", "trial": 0, "turn_idx": 1,
         "role": "assistant", "actor": "agent", "content": "",
         "tool_calls": [{"id": "c1", "name": "get_order_details",
                         "arguments": {"x": 1}, "requestor": "assistant"}],
         "usage": {"prompt_tokens": 3, "completion_tokens": 2},
         "generation_time_seconds": 0.25, "cost_usd": 0.001},
        {"record_kind": "message", "task_id": "3", "trial": 0, "turn_idx": 2,
         "role": "tool", "actor": "environment", "content": "res",
         "tool_call_id": "c1", "usage": None, "cost_usd": 0.0},
    ]


def _v2_records(v1_msgs):
    """用与 online emitter 相同的派生逻辑构造 v2 记录（保证可比）。"""
    from retail_lab.trace_v2 import _message_sha  # noqa: PLC0415

    agent_msgs = [m for m in v1_msgs
                  if m.get("actor") == "agent" and m.get("usage") is not None]
    out = []
    for i, m in enumerate(agent_msgs, 1):
        out.append({"record_kind": "model_call", "trial": 0,
                    "call_id": f"3-0-step-{i}",
                    "response_sha256": _message_sha(m)})
    for c in agent_msgs[0]["tool_calls"] or []:
        out.append({"record_kind": "tool_event", "call_id": c["id"],
                    "arguments_sha256": "a" * 64})
    out.append({"record_kind": "tool_event", "call_id": "c1",
                "result": {"content": "res"}})
    return out


def test_joint_cell_passes_on_consistent_pair():
    v1 = _v1_cell()
    assert check_joint_cell(v1, _v2_records(v1), "3", 0) == []


def test_joint_cell_catches_count_mismatch():
    v1 = _v1_cell()
    v2 = _v2_records(v1)
    v2.append(v2[0])  # 多一条 model_call
    problems = check_joint_cell(v1, v2, "3", 0)
    assert any("J1" in p for p in problems)


def test_joint_cell_catches_sha_drift():
    v1 = _v1_cell()
    v2 = _v2_records(v1)
    v2[0]["response_sha256"] = "tampered"  # sha 漂移（内容被换/污染）
    problems = check_joint_cell(v1, v2, "3", 0)
    assert any("response_sha256 复算不符" in p for p in problems)


def test_joint_cli_with_exclusions(tmp_path, capsys):
    # v1 trace
    v1 = _v1_cell()
    (tmp_path / "v1.jsonl").write_text(
        "\n".join(json.dumps(m) for m in v1) + "\n")
    # v2 dir：一格干净 + 一格污染（sha 漂移）列入排除清单
    v2dir = tmp_path / "v2"
    v2dir.mkdir()
    (v2dir / "runA-3-0.jsonl").write_text(
        "\n".join(json.dumps(r) for r in _v2_records(v1)) + "\n")
    bad = _v2_records(v1)
    bad[0]["response_sha256"] = "polluted"
    (v2dir / "runB-9-0.jsonl").write_text(
        "\n".join(json.dumps(r) for r in bad) + "\n")
    (tmp_path / "excl.json").write_text(json.dumps({"exclude": ["runB-9-0"]}))

    rc = joint_main(["--joint", str(tmp_path / "v1.jsonl"),
                     "--v2-dir", str(v2dir),
                     "--exclude", str(tmp_path / "excl.json")])
    out = capsys.readouterr().out
    assert rc == 0
    assert "PASS runA-3-0" in out
    assert "EXCLUDED runB-9-0" in out  # 污染样本显式排除、不进判定
    assert "0 INCONSISTENT / 1 EXCLUDED" in out
    assert load_exclusions(str(tmp_path / "excl.json")) == {"runB-9-0"}


def test_joint_cli_catches_inconsistent_cell(tmp_path, capsys):
    v1 = _v1_cell()
    (tmp_path / "v1.jsonl").write_text(
        "\n".join(json.dumps(m) for m in v1) + "\n")
    v2dir = tmp_path / "v2"
    v2dir.mkdir()
    bad = _v2_records(v1)
    bad[0]["response_sha256"] = "polluted"
    (v2dir / "runA-3-0.jsonl").write_text(
        "\n".join(json.dumps(r) for r in bad) + "\n")
    rc = joint_main(["--joint", str(tmp_path / "v1.jsonl"),
                     "--v2-dir", str(v2dir)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "INCONSISTENT runA-3-0" in out
    assert "复算不符" in out


# ---- run 级文件隔离（emitter 目录模式，P4 污染整改） ------------------------

def test_run_level_file_isolation(monkeypatch, tmp_path):
    """RETAIL_TRACE_V2_OUT 指向目录 → 按 (run_id, task, trial) 分文件；
    两次不同 run_id 的同格重跑不互撞（P4 b4plus-101 事故的机制修复）。"""
    outdir = tmp_path / "traces"
    outdir.mkdir()
    monkeypatch.setenv("RETAIL_TRACE_V2_OUT", str(outdir))
    monkeypatch.setenv("RETAIL_TRACE_V2_RUN_ID", "run-AAA")
    from retail_lab.agents.online_trace import get_emitter  # noqa: PLC0415

    e1 = get_emitter("101")
    e1.emit_context([], [])
    # 同格第二次 run（不同 run_id）——旧实现会 append 同一文件互撞
    monkeypatch.setenv("RETAIL_TRACE_V2_RUN_ID", "run-BBB")
    e2 = get_emitter("101")
    e2.emit_context([], [])
    files = sorted(p.name for p in outdir.glob("*.jsonl"))
    assert files == ["run-AAA-101--1.jsonl", "run-BBB-101--1.jsonl"]
    # 各文件互不污染：各含自己的记录
    a = (outdir / files[0]).read_text()
    b = (outdir / files[1]).read_text()
    assert a and b and a != b
