"""M0-3b 验收项的自检单测（不联网、不调模型）。

对应 `docs/TASKS.md` M0-3b：
② 依赖锁定的 commit 与 M0-1 一致；
③ `.env.example` 只含键名；
④ 注册入口能在 parser 构造前注册自定义 agent；
⑥ 结果落盘到 `experiments/`。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab.artifacts import collect_new_runs, snapshot_runs
from retail_lab.upstream import (
    UPSTREAM_DIR,
    UpstreamLockError,
    current_commit,
    ensure_locked,
    locked_commit,
)

# docs/M0-UPSTREAM.md §1.1 锁定的版本，独立写死一份做交叉校验：
# 若有人改了 pyproject 而没重新核实上游，这个断言会红。
M0_UPSTREAM_COMMIT = "768f3d8fe8528b4f32a5096f9ed008ae50f48ead"


def test_locked_commit_matches_m0_upstream_doc():
    assert locked_commit() == M0_UPSTREAM_COMMIT


@pytest.mark.skipif(not UPSTREAM_DIR.is_dir(), reason="未克隆 upstream/tau2-bench")
def test_upstream_checkout_matches_lock():
    assert current_commit(UPSTREAM_DIR) == M0_UPSTREAM_COMMIT
    assert ensure_locked(UPSTREAM_DIR) == M0_UPSTREAM_COMMIT


def test_upstream_check_rejects_wrong_commit(tmp_path):
    bogus = tmp_path / "not-a-clone"
    with pytest.raises(UpstreamLockError):
        ensure_locked(bogus)


def test_env_example_has_keys_only():
    text = (REPO_ROOT / ".env.example").read_text()
    assignments = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert assignments, ".env.example 至少要有键名"
    for line in assignments:
        key, sep, value = line.partition("=")
        assert sep == "=", f"不是 KEY=VALUE 形式：{line!r}"
        assert key.isupper(), f"键名应全大写：{key!r}"
        assert value.strip() == "", f"{key} 不得带默认值/密钥：{value!r}"


def test_enhanced_agent_registered_before_parser():
    """跑一次 `run --help`：能看到 `enhanced` 就说明注册早于 parser 构造。"""
    # M76-1：剥宿主残缺 GIT_CONFIG_*（子进程 git 假失败免疫）
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "run_tau2.py"),
            "run",
            "--help",
        ],
        capture_output=True,
        text=True,
        timeout=300,
        env=env,
    )
    output = proc.stdout + proc.stderr
    assert proc.returncode == 0, output
    agent_line = next(
        (line for line in output.splitlines() if "--agent {" in line),
        None,
    )
    assert agent_line is not None, output
    assert "enhanced" in agent_line, agent_line


def test_collect_new_runs_copies_only_new(tmp_path):
    data_root = tmp_path / "upstream-data"
    sims = data_root / "simulations"
    (sims / "old-run").mkdir(parents=True)
    (sims / "old-run" / "results.json").write_text("{}")
    before = snapshot_runs(data_root)

    (sims / "new-run").mkdir()
    (sims / "new-run" / "results.json").write_text('{"run": "new"}')

    dest = tmp_path / "experiments"
    copied = collect_new_runs(data_root, before, dest)

    assert [p.name for p in copied] == ["new-run"]
    assert (dest / "new-run" / "results.json").read_text() == '{"run": "new"}'
    assert not (dest / "old-run").exists()
