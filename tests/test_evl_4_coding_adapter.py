"""EVL-4 先行准备测试：Coding 适配器（程序化成功标准/事件形态/边界）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab.evl_core.protocol import InputBundle  # noqa: E402
from retail_lab.coding_adapter.coding import (  # noqa: E402
    CodingTaskSpec,
    coding_event_indexer,
    coding_outcome,
    load_coding_events,
)


def _bundle(reward=None, **kw):
    return InputBundle(domain="coding", task_id="t1", run_id="r",
                       trace_ref="t.jsonl", official_reward=reward, **kw)


def test_coding_indexer_custom_id_shape():
    """M95-1 注入模式：step:N / cmd:N / file:N 自定义形态可解析；
    核心不假设 ID 语义（TB-1 经 indexer 判定）。"""
    from retail_lab.evl_core.process.constraint import check_tb1_visible
    assert coding_event_indexer("step:5:edit") == 5
    assert coding_event_indexer("cmd:3:python test") == 3
    assert coding_event_indexer("file:0:out.txt#sha") == 0
    assert coding_event_indexer("whatever") is None
    # TB-1 经 Coding indexer：step:7 晚于生效点 2 → 泄漏作废
    from retail_lab.evl_core.process.constraint import Constraint, SourceType
    c = Constraint(constraint_id="cc", requirement="R",
                   source_type=SourceType.POLICY, source_refs=["s"],
                   effective_from_index=2,
                   extraction_basis=["step:7:edit"])
    ok, why = check_tb1_visible(c, event_indexer=coding_event_indexer)
    assert not ok and "泄漏" in why


def test_coding_task_spec_setup_verify(tmp_path):
    """选型支持：脚本化 setup/verify + 文件状态证据（正反例）。"""
    spec = CodingTaskSpec(
        task_id="t1", prompt="写 hello.txt 内容为 hello",
        setup_script="echo init > init.txt",
        verify_script='test "$(cat hello.txt)" = "hello"',
        expected_files={"hello.txt": "hello", "init.txt": "init"})
    spec.run_setup(tmp_path)
    # Agent 未执行 → verify FAIL（反例）
    ok, ev, detail = spec.verify_success(tmp_path)
    assert not ok and ("hello.txt 缺失" in detail or "退出码" in detail)
    # Agent 执行（模拟）→ PASS（正例）
    (tmp_path / "hello.txt").write_text("hello")
    ok2, ev2, detail2 = spec.verify_success(tmp_path)
    assert ok2 and "程序化判定通过" in detail2
    assert any(e.startswith("file:0:") for e in ev2)


def test_coding_task_spec_sha_evidence(tmp_path):
    """文件状态 sha256 证据口径（防内容漂移）。"""
    import hashlib
    (tmp_path / "out.txt").write_text("expected")
    sha = hashlib.sha256(b"expected").hexdigest()
    spec = CodingTaskSpec(task_id="t2", prompt="",
                          expected_files={"out.txt": sha})
    ok, _, _ = spec.verify_success(tmp_path)
    assert ok
    (tmp_path / "out.txt").write_text("tampered")
    ok2, _, detail2 = spec.verify_success(tmp_path)
    assert not ok2 and "sha256 不符" in detail2


def test_coding_outcome_programmatic_authoritative(tmp_path):
    """程序化成功标准为权威（零 LLM）；无 spec 时 reward 回退+缺失 UNKNOWN。"""
    spec = CodingTaskSpec(task_id="t1", prompt="",
                          verify_script="exit 0")
    out = coding_outcome(_bundle(), task_spec=spec, verify_base=tmp_path)
    assert out["outcome"]["task_status"] == "PASS"          # 程序化权威
    assert out["outcome"]["official_reward"] == 1.0
    spec2 = CodingTaskSpec(task_id="t1", prompt="",
                           verify_script="exit 1")
    out2 = coding_outcome(_bundle(reward=None), task_spec=spec2,
                          verify_base=tmp_path)
    assert out2["outcome"]["task_status"] == "FAIL"
    # 无 spec：reward 缺失 → UNKNOWN 不臆断
    out3 = coding_outcome(_bundle(reward=None))
    assert out3["outcome"]["task_status"] == "UNKNOWN"


def test_coding_events_load_evl_schema(tmp_path):
    """轨迹事件装载对齐 evl.v1（step 序携带，历史只读）。"""
    p = tmp_path / "ev.jsonl"
    p.write_text('{"step": 1, "kind": "cmd", "content": "python x.py", '
                 '"exit_code": 0}\n{"step": 2, "kind": "file", "summary": '
                 '"wrote out.txt"}\n')
    before = p.read_bytes()
    events = load_coding_events(p)
    assert len(events) == 2
    assert events[0]["step"] == 1 and events[0]["exit_code"] == 0
    assert events[1]["content"] == "wrote out.txt"
    assert p.read_bytes() == before          # 只读


def test_coding_adapter_no_core_pollution():
    """核心零 Coding 语义断言（沿 evl_core 源码扫描测试模式）。"""
    core_dir = REPO_ROOT / "src/retail_lab/evl_core"
    for p in core_dir.rglob("*.py"):
        src = p.read_text(encoding="utf-8")
        for forbidden in ("verify_script", "CodingTaskSpec", "CodingTask",
                          "hello.txt", "bash -c", "coding_adapter",
                          "step:<"):
            assert forbidden not in src, \
                f"通用核心出现 Coding 语义: {forbidden} in {p}"
