"""M0-3b ⑧（运行时 judge 覆盖）与 ⑦（门禁回归）的自检单测，不联网、不调模型。

对应 `docs/TASKS.md` M0-3b：
⑦ 门禁（`ensure_locked`：commit 一致 + 工作树干净）必须有回归测试，且不满足时确实拒跑；
⑧ 判分模型改**运行时覆盖**而非文件 patch（PC-014），`frozen.json` 记生效值 +
   `is_upstream_default=false`。
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab import judge, upstream  # noqa: E402

# M0-1 §1.4 记录的上游默认 judge（`upstream/tau2-bench/src/tau2/config.py:49-50`）
UPSTREAM_JUDGE_MODEL = "gpt-5.4-mini-2026-03-17"
UPSTREAM_JUDGE_ARGS = {"reasoning_effort": "low"}


@pytest.fixture()
def restore_judge():
    """用例结束后把上下游模块常量与 retail_lab.judge 状态恢复原样。"""
    import tau2.config as config
    import tau2.evaluator.evaluator_nl_assertions as evaluator

    saved = (
        config.DEFAULT_LLM_NL_ASSERTIONS,
        dict(config.DEFAULT_LLM_NL_ASSERTIONS_ARGS),
        evaluator.DEFAULT_LLM_NL_ASSERTIONS,
        dict(evaluator.DEFAULT_LLM_NL_ASSERTIONS_ARGS),
    )
    judge.reset_for_tests()
    yield
    judge.reset_for_tests()
    config.DEFAULT_LLM_NL_ASSERTIONS = saved[0]
    config.DEFAULT_LLM_NL_ASSERTIONS_ARGS = saved[1]
    evaluator.DEFAULT_LLM_NL_ASSERTIONS = saved[2]
    evaluator.DEFAULT_LLM_NL_ASSERTIONS_ARGS = saved[3]


def _load_run_tau2():
    spec = importlib.util.spec_from_file_location(
        "run_tau2_under_test", REPO_ROOT / "scripts" / "run_tau2.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _git(repo: Path, *args: str) -> str:
    # M76-1：宿主残缺 GIT_CONFIG_* 会让子进程 git 假失败，剥掉
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True,
        env=env,
    ).stdout.strip()


# ---------------------------------------------------------------- ⑧ 运行时覆盖


def test_override_sets_both_modules_and_is_recorded(restore_judge):
    record = judge.apply_judge_override()

    import tau2.config as config
    import tau2.evaluator.evaluator_nl_assertions as evaluator

    assert config.DEFAULT_LLM_NL_ASSERTIONS == record["model"] == "anthropic/zai.glm-5"
    assert evaluator.DEFAULT_LLM_NL_ASSERTIONS == record["model"]
    assert config.DEFAULT_LLM_NL_ASSERTIONS_ARGS == record["args"]
    assert evaluator.DEFAULT_LLM_NL_ASSERTIONS_ARGS == record["args"]
    assert record["args"]["api_base"] == "http://127.0.0.1:8787"
    # 判分参数沿用上游默认（V2 §4.3.1）：不许改成 temperature
    assert record["args"]["reasoning_effort"] == "low"
    assert "temperature" not in record["args"]
    assert record["revision"] == "unknown"

    # frozen.json 需要的记账字段（TASKS M0-4 ⑤）
    assert record["source"] == "runtime_override"
    assert record["is_upstream_default"] is False
    assert record["upstream_original"] == {
        "model": UPSTREAM_JUDGE_MODEL,
        "args": UPSTREAM_JUDGE_ARGS,
    }
    assert record["applied_at"] == list(judge.APPLIED_AT)
    assert len(record["code_commit"]) == 40
    assert record["file_patch"] is None


def test_override_keeps_first_upstream_snapshot_and_honours_env(
    restore_judge, monkeypatch
):
    judge.apply_judge_override()
    monkeypatch.setenv("RETAIL_LAB_JUDGE_MODEL", "openai/second-model")
    record = judge.apply_judge_override()

    assert record["model"] == "openai/second-model"
    # 第二次调用不得把第一次的生效值当成「上游默认」
    assert record["upstream_original"]["model"] == UPSTREAM_JUDGE_MODEL


def test_entry_refuses_to_run_without_override(restore_judge):
    with pytest.raises(judge.JudgeOverrideError):
        judge.require_judge_override()

    judge.apply_judge_override()
    assert judge.require_judge_override()["model"] == "anthropic/zai.glm-5"


def test_judge_record_is_none_before_override(restore_judge):
    assert judge.judge_record() is None


# ---------------------------------------------------------------- ⑦ 门禁回归


def _make_repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "up"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    (repo / "f.txt").write_text("x")
    _git(repo, "add", "f.txt")
    _git(repo, "commit", "-qm", "one")
    return repo, _git(repo, "rev-parse", "HEAD")


def test_gate_accepts_clean_tree(tmp_path, monkeypatch):
    repo, sha = _make_repo(tmp_path)
    monkeypatch.setattr(upstream, "locked_commit", lambda: sha)
    assert upstream.ensure_locked(repo) == sha


def test_gate_rejects_commit_drift(tmp_path, monkeypatch):
    repo, _ = _make_repo(tmp_path)
    monkeypatch.setattr(upstream, "locked_commit", lambda: "0" * 40)
    with pytest.raises(upstream.UpstreamLockError) as exc:
        upstream.ensure_locked(repo)
    assert "commit 不符" in str(exc.value)


def test_gate_rejects_dirty_tree(tmp_path, monkeypatch):
    repo, sha = _make_repo(tmp_path)
    monkeypatch.setattr(upstream, "locked_commit", lambda: sha)
    (repo / "untracked.txt").write_text("dirty")
    with pytest.raises(upstream.UpstreamLockError) as exc:
        upstream.ensure_locked(repo)
    assert "工作树不干净" in str(exc.value)
    assert "运行时覆盖" in str(exc.value)


def test_run_tau2_exits_2_when_gate_fails(tmp_path, monkeypatch):
    module = _load_run_tau2()
    monkeypatch.setattr(module, "UPSTREAM_DIR", tmp_path / "missing-clone")
    assert module.main(["run", "--dry-run"]) == 2


def test_run_tau2_applies_judge_before_cli(tmp_path, monkeypatch):
    """入口在交给 tau2.cli 之前必须已完成 judge 覆盖并能报出生效模型。"""
    module = _load_run_tau2()
    repo, sha = _make_repo(tmp_path)
    monkeypatch.setattr(upstream, "locked_commit", lambda: sha)
    monkeypatch.setattr(module, "UPSTREAM_DIR", repo)
    monkeypatch.setattr(module, "data_dir", lambda _: tmp_path / "data")
    monkeypatch.setattr(module, "snapshot_runs", lambda _: {})
    monkeypatch.setattr(module, "collect_new_runs", lambda *a, **k: [])
    captured = {}

    import tau2.cli

    def fake_main() -> None:
        import tau2.evaluator.evaluator_nl_assertions as evaluator

        captured["model"] = evaluator.DEFAULT_LLM_NL_ASSERTIONS

    monkeypatch.setattr(tau2.cli, "main", fake_main)
    from retail_lab import judge as judge_module

    judge_module.reset_for_tests()
    try:
        assert module.main(["run", "--dry-run"]) == 0
    finally:
        judge_module.reset_for_tests()
    assert captured["model"] == "anthropic/zai.glm-5"


# ---------------------------------------------- ⑧b generate 拦截（剥围栏 + 记账）


def test_strip_json_fence_handles_fenced_and_raw():
    assert judge.strip_json_fence('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert judge.strip_json_fence("```\n{\"a\": 1}\n```") == '{"a": 1}'
    assert judge.strip_json_fence('  {"a": 1}  ') == '{"a": 1}'
    assert judge.strip_json_fence(None) is None


def test_override_installs_generate_hook_that_strips_fence(restore_judge, monkeypatch):
    """覆盖后 judge 输出被剥成纯 JSON，并记下实际模型与用量。"""
    import tau2.evaluator.evaluator_nl_assertions as evaluator
    from tau2.data_model.message import AssistantMessage

    judge.apply_judge_override()

    def fake_generate(**kwargs):
        return AssistantMessage(
            role="assistant",
            content='```json\n{"results": []}\n```',
            usage={"prompt_tokens": 11, "completion_tokens": 7},
            cost=0.0001,
            raw_data={"model": "zai.glm-5"},
        )

    monkeypatch.setattr(judge, "_original_generate", fake_generate)
    # hooked_generate 闭包引用模块内的 _original_generate，换掉即可模拟真实响应
    hooked = evaluator.generate
    reply = hooked(model="anthropic/zai.glm-5", call_name="nl_assertions_eval")

    assert reply.content == '{"results": []}'
    calls = judge.judge_calls()
    assert calls[-1]["response_model"] == "zai.glm-5"
    assert calls[-1]["prompt_tokens"] == 11
    assert calls[-1]["fence_stripped"] is True


def test_generate_hook_retries_invalid_json_once(restore_judge, monkeypatch):
    """Reviewer ceb6941：非法 JSON 同请求重试一次，两次调用都留 attempt/sha。"""
    import json

    import tau2.evaluator.evaluator_nl_assertions as evaluator
    from tau2.data_model.message import AssistantMessage

    judge.apply_judge_override()
    judge.reset_calls()
    replies = [
        AssistantMessage(
            role="assistant",
            content='{"results": [',
            usage={"prompt_tokens": 9, "completion_tokens": 3},
            cost=0.0,
            raw_data={"model": "zai.glm-5"},
        ),
        AssistantMessage(
            role="assistant",
            content='```json\n{"results": []}\n```',
            usage={"prompt_tokens": 9, "completion_tokens": 5},
            cost=0.0,
            raw_data={"model": "zai.glm-5"},
        ),
    ]

    def fake_generate(**kwargs):
        return replies.pop(0)

    monkeypatch.setattr(judge, "_original_generate", fake_generate)
    reply = evaluator.generate(model="anthropic/zai.glm-5", call_name="nl_assertions_eval")

    assert json.loads(reply.content) == {"results": []}
    calls = judge.judge_calls()
    assert len(calls) == 2
    assert calls[0]["attempt"] == 1 and calls[0]["judge_retry"] is True
    assert calls[0]["retry_reason"] == "invalid_json"
    assert calls[0]["json_valid"] is False
    assert calls[1]["attempt"] == 2 and calls[1]["json_valid"] is True
    assert calls[0]["response_sha256"] != calls[1]["response_sha256"]


def test_generate_hook_records_two_failures_for_not_evaluated(restore_judge, monkeypatch):
    """两次都非法时 hook 不判 PASS，返回原文让上游报错，调用记录两次都 invalid。"""
    import tau2.evaluator.evaluator_nl_assertions as evaluator
    from tau2.data_model.message import AssistantMessage

    judge.apply_judge_override()
    judge.reset_calls()

    def fake_generate(**kwargs):
        return AssistantMessage(
            role="assistant",
            content='{"results": [',
            usage={"prompt_tokens": 9, "completion_tokens": 3},
            cost=0.0,
            raw_data={"model": "zai.glm-5"},
        )

    monkeypatch.setattr(judge, "_original_generate", fake_generate)
    reply = evaluator.generate(model="anthropic/zai.glm-5", call_name="nl_assertions_eval")

    assert reply.content == '{"results": ['
    calls = judge.judge_calls()
    assert [c["attempt"] for c in calls] == [1, 2]
    assert all(c["json_valid"] is False for c in calls)
    assert calls[1]["judge_retry"] is False


def test_generate_hook_is_idempotent_and_uninstalled(restore_judge):
    import tau2.evaluator.evaluator_nl_assertions as evaluator

    original = evaluator.generate
    judge.install_generate_hook()
    hooked = evaluator.generate
    judge.install_generate_hook()
    assert evaluator.generate is hooked

    judge.uninstall_generate_hook()
    assert evaluator.generate is original


# ------------------------------------------------- ⑧c worker 进程（B1 回归）

JUDGE_BOOT_DIR = REPO_ROOT / "scripts" / "judge_boot"
SRC_DIR = REPO_ROOT / "src"
CHILD_CODE = (
    "import tau2.evaluator.evaluator_nl_assertions as e; "
    "print(e.DEFAULT_LLM_NL_ASSERTIONS, e.DEFAULT_LLM_NL_ASSERTIONS_ARGS)"
)


def _child_env(**extra):
    import os

    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
    env.pop("KARE_JUDGE_CONFIG", None)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(JUDGE_BOOT_DIR), str(SRC_DIR), env.get("PYTHONPATH", "")]
    ).rstrip(os.pathsep)
    env.update(extra)
    return env


def _run_child(code, env):
    return subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True
    )


def _judge_config() -> str:
    import json

    return json.dumps(
        {
            "model": "anthropic/zai.glm-5",
            "args": {"reasoning_effort": "low", "api_base": "http://127.0.0.1:8787"},
            "base_url": "http://127.0.0.1:8787",
            "revision": "zai.glm-5",
        }
    )


def test_child_process_gets_override_via_sitecustomize():
    """B1：worker 是独立解释器，靠 PYTHONPATH 的 sitecustomize 才能吃到覆盖。"""
    result = _run_child(CHILD_CODE, _child_env(KARE_JUDGE_CONFIG=_judge_config()))
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("anthropic/zai.glm-5 ")
    assert "reasoning_effort" in result.stdout
    assert "[judge_boot]" in result.stderr


def test_child_process_without_config_keeps_upstream_default():
    result = _run_child(CHILD_CODE, _child_env())
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("gpt-5.4-mini-2026-03-17 ")
    assert "[judge_boot]" not in result.stderr


def test_worker_module_import_gets_override():
    """`python -m tau2.runner.worker` 的导入路径也必须有覆盖（只导入即退出）。"""
    code = "import tau2.runner.worker; " + CHILD_CODE
    result = _run_child(code, _child_env(KARE_JUDGE_CONFIG=_judge_config()))
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("anthropic/zai.glm-5 ")
    assert "[judge_boot]" in result.stderr


# --------------------------------------- ⑧d 配置坏掉必须拒绝启动（fail closed）


def test_bad_config_kills_child_instead_of_running():
    """sitecustomize 的异常会被 CPython 吞掉，必须 os._exit(78) 才能拦住 worker。"""
    env = _child_env(KARE_JUDGE_CONFIG="{not json")
    result = _run_child("print('CHILD RAN')", env)
    assert result.returncode == 78, (result.returncode, result.stderr)
    assert "CHILD RAN" not in result.stdout
    assert "KARE_JUDGE_CONFIG 不是合法 JSON" in result.stderr


def test_missing_retail_lab_kills_child(tmp_path):
    """retail_lab 不可导入时也不能让 worker 带着上游默认 judge 继续跑。"""
    blocker = tmp_path / "blocker"
    (blocker / "retail_lab").mkdir(parents=True)
    (blocker / "retail_lab" / "__init__.py").write_text(
        'raise ImportError("blocked for test")\n'
    )
    env = _child_env(KARE_JUDGE_CONFIG=_judge_config())
    env["PYTHONPATH"] = os.pathsep.join([str(blocker), env["PYTHONPATH"]])
    result = _run_child("print('CHILD RAN')", env)
    assert result.returncode == 78, (result.returncode, result.stderr)
    assert "CHILD RAN" not in result.stdout
    assert "retail_lab 不可导入" in result.stderr
