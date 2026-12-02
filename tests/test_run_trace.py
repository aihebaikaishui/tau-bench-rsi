"""M0-4 ④：`scripts/run_trace.py` 的记录转换与 frozen 两阶段（不跑模型）。"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab import judge as judge_mod  # noqa: E402
from retail_lab import trace as trace_mod  # noqa: E402


def _load_run_trace():
    path = REPO_ROOT / "scripts" / "run_trace.py"
    spec = importlib.util.spec_from_file_location("run_trace_under_test", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def rt():
    return _load_run_trace()


@pytest.fixture()
def pricing(rt):
    return rt.load_pricing()


@pytest.fixture()
def judge_on(monkeypatch):
    monkeypatch.setenv("KARE_GATEWAY_KEY", "test-key")
    judge_mod.apply_judge_override()
    yield
    judge_mod.reset_for_tests()


def _message(role: str, content=None, tool_calls=None, **extra):
    base = dict(
        role=role,
        content=content,
        tool_calls=tool_calls,
        usage=extra.pop("usage", None),
        raw_data=extra.pop("raw_data", None),
        generation_time_seconds=extra.pop("generation_time_seconds", None),
        timestamp=extra.pop("timestamp", None),
        cost=extra.pop("cost", None),
    )
    base.update(extra)
    return SimpleNamespace(**base)


def _call(id_="call_1", name="get_order_details", arguments=None, requestor="assistant"):
    return SimpleNamespace(id=id_, name=name, arguments=arguments, requestor=requestor)


def _run(messages, reward_info, termination="agent_stop", duration=12.5):
    return SimpleNamespace(
        get_messages=lambda: messages,
        reward_info=reward_info,
        termination_reason=termination,
        duration=duration,
        agent_cost=0.11,
        user_cost=0.21,
        agent_usage={"prompt_tokens": 100, "completion_tokens": 20},
        seed=7,
        task_id="6",
    )


def _task(assertions):
    return SimpleNamespace(
        id="6",
        evaluation_criteria=SimpleNamespace(nl_assertions=assertions),
    )


# --------------------------------------------------------------------------- #
# 价目
# --------------------------------------------------------------------------- #


def test_pricing_cost_is_tokens_times_frozen_price(rt, pricing):
    # agent=Kimi K3: 3.00 / 15.00；judge=zai.glm-5: 1.00 / 3.20（USD per 1M tokens）
    assert rt.message_cost(pricing, "agent", 1_000_000, 0) == pytest.approx(3.0)
    assert rt.message_cost(pricing, "judge", 0, 1_000_000) == pytest.approx(3.2)
    assert rt.message_cost(pricing, "agent", 257, 105) == pytest.approx(
        257 / 1e6 * 3.00 + 105 / 1e6 * 15.00
    )


def test_pricing_model_id_strips_provider_prefix(rt):
    assert rt._model_id_for_pricing("openai/global.moonshotai.kimi-k3") == "global.moonshotai.kimi-k3"
    assert rt._model_id_for_pricing("anthropic/zai.glm-5") == "zai.glm-5"
    assert rt._model_id_for_pricing("zai.glm-5") == "zai.glm-5"


def test_m1_6_tri_role_config_passes_guard(rt, pricing):
    """M1-6 实际配置：agent=K3、user/judge=GLM-5，必须能通过 fail-closed。"""
    rt.enforce_pricing_coverage(
        pricing,
        {
            "agent": "openai/global.moonshotai.kimi-k3",
            "user_simulator": "anthropic/zai.glm-5",
            "judge": "anthropic/zai.glm-5",
        },
    )


def test_pricing_coverage_rejects_actual_model_mismatch(rt, pricing):
    """ADR-0015：实际模型与 roles 映射不一致时必须拒跑，不得静默按别家单价记账。"""
    with pytest.raises(SystemExit) as exc:
        rt.enforce_pricing_coverage(
            pricing,
            {
                "agent": "anthropic/zai.glm-5",
                "user_simulator": "anthropic/zai.glm-5",
                "judge": "anthropic/zai.glm-5",
            },
        )
    message = str(exc.value)
    assert "roles.agent.model" in message
    assert "实际模型 zai.glm-5" in message


def test_pricing_coverage_rejects_missing_model_entry(rt, pricing):
    import copy

    broken = copy.deepcopy(pricing)
    del broken["models"]["global.moonshotai.kimi-k3"]
    with pytest.raises(SystemExit, match="models 中缺 input_per_1m/output_per_1m"):
        rt.enforce_pricing_coverage(
            broken,
            {
                "agent": "openai/global.moonshotai.kimi-k3",
                "user_simulator": "anthropic/zai.glm-5",
                "judge": "anthropic/zai.glm-5",
            },
        )


def test_kimi_prices_match_aws_model_cards(rt, pricing):
    """官方 model card（Standard、Global CRIS），2026-11-26 查询。"""
    k3 = pricing["models"]["global.moonshotai.kimi-k3"]
    assert (k3["input_per_1m"], k3["output_per_1m"]) == (3.00, 15.00)
    assert (k3["cache_read_per_1m"], k3["cache_write_per_1m"]) == (0.30, 3.75)
    k31 = pricing["models"]["global.moonshotai.kimi-k3.1"]
    assert (k31["input_per_1m"], k31["output_per_1m"]) == (4.00, 20.00)
    assert (k31["cache_read_per_1m"], k31["cache_write_per_1m"]) == (0.20, 5.00)
    assert pricing["version"] == "2026-11-26.4"


def test_missing_tokens_gives_none_not_zero(rt, pricing):
    assert rt.message_cost(pricing, "agent", None, 10) is None
    assert rt.message_cost(pricing, "agent", 10, None) is None
    assert rt.message_cost(pricing, "agent", None, None) is None


def test_unknown_role_gives_none(rt, pricing):
    assert rt.message_cost(pricing, "nobody", 1, 1) is None


# --------------------------------------------------------------------------- #
# 记录转换
# --------------------------------------------------------------------------- #


def test_message_records_map_roles_and_costs(rt, pricing):
    messages = [
        _message("user", "hi", usage={"prompt_tokens": 10, "completion_tokens": 5}),
        _message(
            "assistant",
            None,
            tool_calls=[_call()],
            usage={"prompt_tokens": 100, "completion_tokens": 20},
            cost=0.11,
            raw_data={
                "usage": {
                    "prompt_tokens_details": {"cached_tokens": 64, "cache_write_tokens": 12}
                }
            },
        ),
        _message(
            "tool",
            "ok",
            id="call_1",
            requestor="assistant",
            execution_status="executed",
            error=None,
        ),
    ]
    records = rt.message_records(_run(messages, None), task_id="6", trial=0, pricing=pricing)
    assert [r["turn_idx"] for r in records] == [0, 1, 2]
    assert [r["actor"] for r in records] == ["user_simulator", "agent", "environment"]
    assert records[0]["cost_usd"] == pytest.approx(10 / 1e6 * 1.0 + 5 / 1e6 * 3.2)
    assert records[1]["tool_calls"] == [
        {"id": "call_1", "name": "get_order_details", "arguments": None, "requestor": "assistant"}
    ]
    assert records[1]["usage"]["cached_input_tokens"] == 64
    assert records[1]["usage"]["cache_write_input_tokens"] == 12
    assert records[1]["upstream_cost_usd"] == 0.11
    assert records[1]["price_table_version"] == pricing["version"]
    assert records[2]["tool_call_id"] == "call_1"
    assert records[2]["execution_status"] == "executed"
    assert records[2]["cost_usd"] is None and records[2]["price_table_version"] is None


def test_message_records_keep_null_usage_when_upstream_missing(rt, pricing):
    records = rt.message_records(_run([_message("assistant", "x")], None), task_id="6", trial=0, pricing=pricing)
    assert records[0]["usage"] is None
    assert records[0]["cost_usd"] is None


def test_reward_record_uses_upstream_reward_and_sums_costs(rt, pricing):
    messages = [
        _message("user", "hi", usage={"prompt_tokens": 10, "completion_tokens": 5}),
        _message("assistant", "hello", usage={"prompt_tokens": 100, "completion_tokens": 20}),
    ]
    info = SimpleNamespace(
        reward=0.75,
        reward_basis=["DB", "NL_ASSERTION"],
        reward_breakdown=None,
        db_check=None,
        action_checks=None,
        communicate_checks=None,
        env_assertions=None,
        nl_assertions=[],
    )
    run = _run(messages, info)
    message_records = rt.message_records(run, task_id="6", trial=0, pricing=pricing)
    reward = rt.reward_record(
        run, task=_task([]), task_id="6", trial=0, pricing=pricing, messages=message_records
    )
    assert reward["evaluated"] is True
    assert reward["reward"] == 0.75
    assert reward["nl_assertion_count"] == 0
    assert reward["agent_cost_usd"] == pytest.approx(100 / 1e6 * 3.0 + 20 / 1e6 * 15.0)
    assert reward["upstream_agent_cost_usd"] == 0.11
    assert reward["termination_reason"] == "agent_stop"


def test_reward_record_marks_not_evaluated_for_max_steps(rt, pricing):
    info = SimpleNamespace(
        reward=0.0,
        reward_basis=None,
        reward_breakdown=None,
        db_check=None,
        action_checks=None,
        communicate_checks=None,
        env_assertions=None,
        nl_assertions=[],
    )
    run = _run([_message("assistant", "x")], info, termination="max_steps")
    reward = rt.reward_record(
        run, task=_task([]), task_id="6", trial=0, pricing=pricing, messages=rt.message_records(
            run, task_id="6", trial=0, pricing=pricing
        )
    )
    assert reward["evaluated"] is False
    assert reward["reward"] == 0.0


def test_assertion_records_use_task_text_and_judge_triple(rt, judge_on):
    task = _task(["A 断言", "B 断言", "C 断言"])
    checks = [
        SimpleNamespace(nl_assertion="A 断言", met=True, justification="ok"),
        SimpleNamespace(nl_assertion="B 断言", met=False, justification="没做到"),
    ]
    run = _run([], SimpleNamespace(nl_assertions=checks))
    records, errors = rt.assertion_records(
        run, task=task, task_id="6", trial=0, call_id="call-0", prompt_sha256="deadbeef"
    )
    assert [r["assertion_index"] for r in records] == [0, 1]
    assert [r["assertion_text"] for r in records] == ["A 断言", "B 断言"]
    assert records[1]["met"] is False
    assert records[0]["judge"] == {
        "provider": "anthropic",
        "model": judge_mod.JUDGE_MODEL_DEFAULT,
        "revision": judge_mod.revision(),
    }
    assert records[0]["prompt_sha256"] == "deadbeef"
    assert len(errors) == 1
    assert errors[0]["kind"] == "judge_missing_assertion"
    assert errors[0]["missing_assertion_indices"] == [2]


def test_assertion_records_skip_when_no_reward_info(rt):
    task = _task(["A 断言"])
    run = _run([], None, termination="too_many_errors")
    records, errors = rt.assertion_records(
        run, task=task, task_id="6", trial=0, call_id=None, prompt_sha256=None
    )
    assert records == []
    assert errors == []


def test_assertion_records_skip_non_evaluated_with_reward_info(rt):
    """真实形状：RewardInfo 存在但 nl_assertions 为空、终止原因是 too_many_errors。"""
    task = _task(["A 断言", "B 断言"])
    info = SimpleNamespace(
        reward=0.0,
        reward_basis=None,
        reward_breakdown=None,
        db_check=None,
        action_checks=None,
        communicate_checks=None,
        env_assertions=None,
        nl_assertions=[],
    )
    run = _run([], info, termination="too_many_errors")
    records, errors = rt.assertion_records(
        run, task=task, task_id="6", trial=0, call_id=None, prompt_sha256=None
    )
    assert records == []
    assert errors == []


def test_assertion_records_skip_max_steps_with_reward_info(rt):
    task = _task(["A 断言"])
    info = SimpleNamespace(
        reward=0.0,
        reward_basis=None,
        reward_breakdown=None,
        db_check=None,
        action_checks=None,
        communicate_checks=None,
        env_assertions=None,
        nl_assertions=[],
    )
    run = _run([], info, termination="max_steps")
    records, errors = rt.assertion_records(
        run, task=task, task_id="6", trial=0, call_id=None, prompt_sha256=None
    )
    assert records == []
    assert errors == []


def test_assertion_records_ignore_extra_checks(rt, judge_on):
    task = _task(["只有一条"])
    checks = [
        SimpleNamespace(nl_assertion="只有一条", met=True, justification="ok"),
        SimpleNamespace(nl_assertion="多出来的", met=True, justification="?"),
    ]
    records, errors = rt.assertion_records(
        _run([], SimpleNamespace(nl_assertions=checks)),
        task=task,
        task_id="6",
        trial=0,
        call_id=None,
        prompt_sha256=None,
    )
    assert len(records) == 1
    assert errors == []


def test_judge_call_records_price_and_identity(rt, pricing, judge_on):
    calls = [
        {
            "requested_model": "anthropic/zai.glm-5",
            "reasoning_effort": "low",
            "temperature": None,
            "prompt_tokens": 257,
            "completion_tokens": 105,
            "upstream_cost_usd": 0.000593,
            "system_prompt_sha256": "abc",
            "fence_stripped": True,
        }
    ]
    records = rt.judge_call_records(calls, task_id="6", trial=0, pricing=pricing, start_index=3)
    assert records[0]["call_id"] == "call-3"
    assert records[0]["provider"] == "anthropic"
    assert records[0]["reasoning_effort"] == "low"
    assert records[0]["cost_usd"] == pytest.approx(257 / 1e6 * 1.0 + 105 / 1e6 * 3.2)
    assert records[0]["upstream_cost_usd"] == 0.000593


def test_db_snapshot_is_canonical(rt):
    class FakeDB:
        def model_dump(self):
            return {
                "b": [{"y": 2, "x": 1.0}, {"y": 1, "x": 2.0}],
                "a": 1.23456789,
            }

    env = SimpleNamespace(tools=SimpleNamespace(db=FakeDB()))
    record = rt.db_snapshot_record(task_id="6", trial=0, environment=env)
    assert record["db"]["a"] == 1.234568  # round 6
    assert record["db"]["b"][0] == {"x": 1.0, "y": 2}  # 对象列表按 canonical 字符串排序
    assert record["db"]["b"][1] == {"x": 2.0, "y": 1}
    assert record["db_normalization"] == "db-canon-v1"


# --------------------------------------------------------------------------- #
# frozen 两阶段 + 全链路校验
# --------------------------------------------------------------------------- #


def test_frozen_two_phase_and_trace_roundtrip(rt, pricing, judge_on, tmp_path, monkeypatch):
    frozen = rt.build_frozen(
        exp_id="unit-test",
        group="dry-run",
        mode="dry-run",
        task_ids=["6"],
        task_split="retail_50",
        task_set_path=rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json",
        seed=7,
        num_trials=1,
        max_steps=20,
        pricing=pricing,
        agent_impl="llm_agent",
        llm_agent="anthropic/zai.glm-5",
        llm_user="anthropic/zai.glm-5",
    )
    assert frozen["judges"]["nl_assertions"]["model"] == "anthropic/zai.glm-5"
    assert frozen["tasks"]["n"] == 1
    assert frozen["pricing"]["version"] == pricing["version"]
    assert frozen["max_errors"] == 10

    frozen_path = tmp_path / "frozen.json"
    rt.write_frozen(frozen_path, frozen)
    payload = json.loads(frozen_path.read_text(encoding="utf-8"))
    assert payload["finish"] is None
    assert payload["frozen_sha256"] == trace_mod.compute_frozen_sha256(payload["frozen"])

    task = _task(["A 断言"])
    checks = [SimpleNamespace(nl_assertion="A 断言", met=True, justification="ok")]
    info = SimpleNamespace(
        reward=1.0,
        reward_basis=["NL_ASSERTION"],
        reward_breakdown=None,
        db_check=None,
        action_checks=None,
        communicate_checks=None,
        env_assertions=None,
        nl_assertions=checks,
    )
    run = _run(
        [
            _message("user", "hi", usage={"prompt_tokens": 10, "completion_tokens": 5}),
            _message("assistant", "hello", usage={"prompt_tokens": 100, "completion_tokens": 20}),
        ],
        info,
    )
    messages = rt.message_records(run, task_id="6", trial=0, pricing=pricing)
    calls = rt.judge_call_records(
        [
            {
                "requested_model": "anthropic/zai.glm-5",
                "reasoning_effort": "low",
                "temperature": None,
                "prompt_tokens": 257,
                "completion_tokens": 105,
                "system_prompt_sha256": "abc",
            }
        ],
        task_id="6",
        trial=0,
        pricing=pricing,
    )
    assertions, assertion_errors = rt.assertion_records(
        run, task=task, task_id="6", trial=0, call_id=calls[0]["call_id"], prompt_sha256="abc"
    )
    for record in assertions:
        record["call_id"] = calls[0]["call_id"]
    reward = rt.reward_record(run, task=task, task_id="6", trial=0, pricing=pricing, messages=messages)

    class FakeDB:
        def model_dump(self):
            return {"a": 1}

    records = [
        rt.make_run_meta(frozen_block=frozen, run_id="run-1", task_ids=["6"], seed=7),
        *messages,
        *calls,
        *assertions,
        *assertion_errors,
        reward,
        rt.db_snapshot_record(
            task_id="6", trial=0, environment=SimpleNamespace(tools=SimpleNamespace(db=FakeDB()))
        ),
    ]
    run_end = rt.make_run_end(
        records=records,
        pricing=pricing,
        cost_by_role={
            "agent": reward["agent_cost_usd"],
            "user_simulator": reward["user_cost_usd"],
            "judge": calls[0]["cost_usd"],
        },
        tokens_by_role={},
    )
    records.append(run_end)
    rt.stamp_run_id(records, "run-1")
    rt.seal_trace(records)

    trace_path = tmp_path / "trace.jsonl"
    rt.write_trace(trace_path, records)
    rt.finish_frozen(
        frozen_path,
        trace_sha256=records[0]["trace_sha256"],
        n_records=len(records),
        counters={"n_scored": run_end["n_scored"], "n_infra_error": run_end["n_infra_error"]},
    )

    loaded = trace_mod.load_trace(trace_path)
    trace_mod.validate_records(loaded, frozen=payload["frozen"])
    finished = json.loads(frozen_path.read_text(encoding="utf-8"))
    assert finished["finish"]["trace_sha256"] == records[0]["trace_sha256"]
    assert finished["frozen_sha256"] == payload["frozen_sha256"]  # frozen 未被改


def test_frozen_requires_judge_override(rt, pricing, monkeypatch):
    judge_mod.reset_for_tests()
    with pytest.raises(SystemExit) as exc:
        rt.build_frozen(
            exp_id="x",
            group="dry-run",
            mode="dry-run",
            task_ids=["6"],
            task_split="retail_50",
            task_set_path=rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json",
            seed=0,
            num_trials=1,
            max_steps=10,
            pricing=pricing,
            agent_impl="llm_agent",
            llm_agent="anthropic/zai.glm-5",
            llm_user="anthropic/zai.glm-5",
        )
    assert "judge 未覆盖" in str(exc.value)


def test_cli_rejects_tasks_outside_subset(rt, monkeypatch):
    monkeypatch.setattr(rt, "ensure_locked", lambda: None)
    with pytest.raises(SystemExit) as exc:
        rt.main(["--exp-id", "x", "--task-ids", "999", "--mode", "experiment", "--group", "g"])
    assert exc.value.code == 2


def test_cli_requires_full_test_set_without_allow_partial(rt, monkeypatch):
    with pytest.raises(SystemExit) as exc:
        rt._check_subset(["6"], "retail_50", allow_partial=False)
    assert exc.value.code == 2


def test_cli_allows_partial_with_flag(rt):
    rt._check_subset(["6"], "retail_50", allow_partial=True)  # 不抛


def test_cli_rejects_duplicate_task_ids(rt):
    with pytest.raises(SystemExit) as exc:
        rt._check_subset(["6", "6"], "retail_50", allow_partial=True)
    assert exc.value.code == 2


def test_cli_rejects_dry_run_mode(rt, monkeypatch):
    monkeypatch.setattr(rt, "ensure_locked", lambda: None)
    with pytest.raises(SystemExit) as exc:
        rt.main(["--exp-id", "x", "--task-ids", "6", "--mode", "dry-run"])
    assert "dry-run" in str(exc.value)


def test_subset_gate_rejects_sha_drift(rt, monkeypatch, tmp_path):
    """subset 内容变了（sha256 与 text.json 冻结值不符）→ 退出码 2，按上游约定要换新 subset 名。"""
    root = tmp_path / "upstream"
    subset_dir = root / "data" / "tau2" / "task_subsets"
    subset_dir.mkdir(parents=True)
    (subset_dir / "retail_50.json").write_text(
        json.dumps({"task_ids": [str(i) for i in range(50)]}), encoding="utf-8"
    )
    manifest_dir = root / "data" / "tau2" / "benchmarks"
    manifest_dir.mkdir(parents=True)
    (manifest_dir / "text.json").write_text(
        json.dumps({"task_subsets": {"retail": {"name": "retail_50", "sha256": "0" * 64}}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(rt, "UPSTREAM_DIR", root)
    with pytest.raises(SystemExit) as exc:
        rt._check_subset(["6"], "retail_50", allow_partial=True)
    assert exc.value.code == 2


def test_subset_gate_accepts_frozen_sha(rt, monkeypatch, tmp_path):
    """sha256 与冻结值一致时放行。"""
    import hashlib

    root = tmp_path / "upstream"
    subset_dir = root / "data" / "tau2" / "task_subsets"
    subset_dir.mkdir(parents=True)
    payload = json.dumps({"task_ids": [str(i) for i in range(50)]}).encode()
    (subset_dir / "retail_50.json").write_bytes(payload)
    manifest_dir = root / "data" / "tau2" / "benchmarks"
    manifest_dir.mkdir(parents=True)
    (manifest_dir / "text.json").write_text(
        json.dumps(
            {
                "task_subsets": {
                    "retail": {"name": "retail_50", "sha256": hashlib.sha256(payload).hexdigest()}
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(rt, "UPSTREAM_DIR", root)
    rt._check_subset(["6"], "retail_50", allow_partial=True)  # 不抛


def test_max_steps_defaults_to_locked_200(rt, monkeypatch, tmp_path):
    """--max-steps 默认沿用 V2 §8.2 / 上游 config.py:4 的 200，不是上游旧默认 100。"""
    captured: dict = {}

    def fake_build_frozen(**kwargs):
        captured.update(kwargs)
        raise SystemExit("captured")

    monkeypatch.setattr(rt, "ensure_locked", lambda: None)
    monkeypatch.setattr(rt, "_check_subset", lambda *a, **k: None)
    monkeypatch.setattr(rt, "load_pricing", lambda: {"version": "x", "models": {}})
    monkeypatch.setattr(judge_mod, "apply_judge_override", lambda *a, **k: {})
    monkeypatch.setattr(judge_mod, "require_judge_override", lambda: None)
    monkeypatch.setattr(rt, "enforce_pricing_coverage", lambda *a, **k: None)
    monkeypatch.setattr(rt, "build_frozen", fake_build_frozen)
    monkeypatch.setattr(
        rt,
        "make_run_meta",
        lambda **k: {
            "record_kind": "run_meta",
            "schema_version": "m0-4/1",
            "run_id": k["run_id"],
            "exp_id": "abort-test",
            "group": "g",
            "mode": "experiment",
            "data_source": "upstream",
            "created_at": "2026-11-26T00:00:00Z",
            "upstream_commit": "x",
            "upstream_version": "x",
            "task_split": "retail_50",
            "task_ids": ["6", "46"],
            "seed": 20261124,
            "num_trials": 1,
            "max_steps": 200,
            "trace_sha256": "",
            "frozen_sha256": "f",
        },
    )
    with pytest.raises(SystemExit):
        rt.main(
            [
                "--exp-id",
                "x",
                "--group",
                "g",
                "--task-ids",
                "6",
                "--allow-partial",
                "--output",
                str(tmp_path / "out"),
            ]
        )
    assert captured["max_steps"] == 200


def test_smoke_split_uses_project_frozen_ids(rt):
    """本项目冻结划分 data/splits/retail50/smoke.json = 3 46 67 76 99（M0-6）。"""
    rt._check_subset(["3", "46", "67", "76", "99"], "smoke", allow_partial=False)


def test_smoke_split_rejects_id_outside(rt):
    with pytest.raises(SystemExit) as exc:
        rt._check_subset(["6"], "smoke", allow_partial=True)
    assert exc.value.code == 2


# --------------------------------------------------------------------------- #
# frozen 的审计字段（Chief m02075 MAJOR + 4 MINOR、m02137 argv）
# --------------------------------------------------------------------------- #


def _frozen_for_audit(rt, pricing, task_set_path, **kwargs):
    params = dict(
        exp_id="audit-test",
        group="calibration",
        mode="experiment",
        task_ids=["3"],
        task_split="smoke",
        task_set_path=task_set_path,
        seed=0,
        num_trials=1,
        max_steps=20,
        pricing=pricing,
        agent_impl="enhanced",
        llm_agent="anthropic/zai.glm-5",
        llm_user="anthropic/zai.glm-5",
        run_argv=["scripts/run_trace.py", "--exp-id", "audit-test", "--task-ids", "3"],
    )
    params.update(kwargs)
    return rt.build_frozen(**params)


def test_frozen_is_upstream_default_means_all_of_impl_model_args(rt, pricing, judge_on):
    task_set = rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json"
    frozen = _frozen_for_audit(rt, pricing, task_set)

    # 换了模型 ⇒ 不是上游默认；但 upstream_original 记上游默认值（语义统一，MAJOR）
    assert frozen["agent"]["is_upstream_default"] is False
    assert frozen["agent"]["upstream_original"]["implementation"] == "llm_agent"
    assert frozen["agent"]["upstream_original"]["model"] == "gpt-4.1-2025-04-14"
    assert frozen["agent"]["upstream_original"]["args"]["temperature"] == 0.0
    assert frozen["user_simulator"]["is_upstream_default"] is False
    assert frozen["user_simulator"]["upstream_original"]["model"] == "gpt-4.1-2025-04-14"
    assert frozen["judges"]["nl_assertions"]["is_upstream_default"] is False

    # 上游默认组合时才是 true
    default = _frozen_for_audit(
        rt, pricing, task_set, agent_impl="llm_agent", llm_agent="gpt-4.1-2025-04-14"
    )
    assert default["agent"]["is_upstream_default"] is True

    # MINOR-3：采样参数也要参与比较——实现与模型都对、但显式改了 temperature ⇒ false
    tweaked = _frozen_for_audit(
        rt,
        pricing,
        task_set,
        agent_impl="llm_agent",
        llm_agent="gpt-4.1-2025-04-14",
        agent_temperature=0.7,
    )
    assert tweaked["agent"]["is_upstream_default"] is False


def test_frozen_prompt_sha256_is_never_bare_null(rt, pricing, judge_on):
    task_set = rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json"
    frozen = _frozen_for_audit(rt, pricing, task_set, agent_impl="llm_agent")
    agent_sha = frozen["agent"]["prompt_sha256"]
    assert isinstance(agent_sha, str) and len(agent_sha) == 64  # 真实采到
    # user simulator prompt 分两段：模板文件 sha256 + 逐任务 instructions sha256
    user = frozen["user_simulator"]
    assert isinstance(user["prompt_sha256"], str) and len(user["prompt_sha256"]) == 64
    assert user["prompt_sha256_by_task"]["3"]
    assert len(user["prompt_sha256_by_task"]["3"]) == 64
    assert "prompt_sha256_by_task" in user["prompt_sha256_scope"]
    # MINOR-5：guidelines.py 的 sha256 与模板并列记
    assert len(user["prompt_sha256_files"]["guidelines.py"]) == 64
    assert len(user["prompt_sha256_files"]["user_simulator.py"]) == 64
    assert frozen["agent"]["prompt_sha256_scope"]

    # MINOR-4：非上游 agent 实现不挂上游 prompt 的 hash，显式 N/A 且说明原因
    other = _frozen_for_audit(rt, pricing, task_set)  # agent_impl="enhanced"
    assert other["agent"]["prompt_sha256"].startswith("N/A：非上游 agent 实现")
    assert "enhanced" in other["agent"]["prompt_sha256"]
    assert other["agent"]["prompt_sha256_scope"].startswith("N/A：")


def test_frozen_code_status_fingerprint_excludes_experiments(rt, pricing, judge_on):
    task_set = rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json"
    frozen = _frozen_for_audit(rt, pricing, task_set)
    code = frozen["code"]
    assert code["project_status_excluded"] == ["experiments/**"]
    assert isinstance(code["project_status_sha256"], str) and len(code["project_status_sha256"]) == 64
    assert isinstance(code["project_status_n"], int)
    assert "project_dirty" in code


def test_frozen_clone_date_renamed_to_commit_committed_at(rt, pricing, judge_on):
    task_set = rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json"
    frozen = _frozen_for_audit(rt, pricing, task_set)
    assert "clone_date" not in frozen["upstream"]
    assert frozen["upstream"]["commit_committed_at"]


def test_frozen_budget_comes_from_run_config_and_fx_file(rt, pricing, judge_on):
    task_set = rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json"
    # MINOR-6：汇率从 configs/fx.yaml 读，测试不写死 7.25
    fx = rt.load_fx()
    rate = fx["fx_cny_per_usd"]
    assert rate > 0
    frozen = _frozen_for_audit(rt, pricing, task_set, fx=fx, cap_cny=20.0, approved_by="user")
    budget = frozen["budget"]
    assert budget["approved_by"] == "user"
    assert budget["cap_amount"] == pytest.approx(20.0)
    assert budget["cap_currency"] == "CNY"
    assert budget["cap_usd"] == pytest.approx(round(20.0 / rate, 2))
    assert budget["fx"]["version"] == fx["version"]
    assert budget["fx"]["as_of"] and budget["fx"]["source"]

    # 没传上限：脚本不替用户设限，如实记 null
    bare = _frozen_for_audit(rt, pricing, task_set, fx=fx)
    assert bare["budget"]["cap_amount"] is None
    assert bare["budget"]["cap_usd"] is None
    assert bare["budget"]["approved_by"] is None

    # MINOR-1：scope / approved_at 由 run 配置传入，不写死 M0 口径
    scoped = _frozen_for_audit(
        rt,
        pricing,
        task_set,
        fx=fx,
        cap_cny=20.0,
        approved_by="user",
        approved_at="2026-11-24T20:00:00+08:00",
        budget_scope="M1 A 组 50×3 的上限",
    )
    assert scoped["budget"]["approved_at"] == "2026-11-24T20:00:00+08:00"
    assert scoped["budget"]["scope"] == "M1 A 组 50×3 的上限"
    assert "M0 阶段总花费" not in (scoped["budget"]["scope"] or "")


def test_frozen_records_argv_for_replay(rt, pricing, judge_on, monkeypatch):
    task_set = rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json"
    frozen = _frozen_for_audit(rt, pricing, task_set)
    run = frozen["run"]
    assert run["argv"][:2] == ["scripts/run_trace.py", "--exp-id"]
    assert "--task-ids" in run["command"]
    # MINOR-2：cwd 断言改成绝对路径判断，换目录跑不红
    assert Path(run["cwd"]).is_absolute()
    assert run["python"]

    # MAJOR：run_argv=None 时 command 也必须可原样重放（含解释器与脚本名 argv[0]）
    monkeypatch.setattr(rt.sys, "argv", ["scripts/run_trace.py", "--exp-id", "audit-test"])
    implicit = _frozen_for_audit(rt, pricing, task_set, run_argv=None)
    assert implicit["run"]["argv"] == ["scripts/run_trace.py", "--exp-id", "audit-test"]
    assert implicit["run"]["command"].startswith("python scripts/run_trace.py")
    assert "--exp-id" in implicit["run"]["command"]


def test_project_status_ignores_untracked_experiments_file(rt, tmp_path):
    """MINOR-2：experiments/ 下新增未跟踪文件不算 dirty（真实文件探针）。"""
    probe_dir = rt.REPO_ROOT / "experiments"
    probe_dir.mkdir(exist_ok=True)
    before = rt._project_status()  # 开发期工作树本身可能是脏的，只比增量
    probe = probe_dir / "_status_probe_untracked.json"
    probe.write_text("{}", encoding="utf-8")
    try:
        after = rt._project_status()
        assert after["project_status_excluded"] == ["experiments/**"]
        assert after["project_status_n"] == before["project_status_n"]
        assert after["project_status_sha256"] == before["project_status_sha256"]
    finally:
        probe.unlink(missing_ok=True)


# --------------------------------------------------------------------------- #
# M1-0 ② / M1-2 ①：采样参数 CLI 与 workers 落盘
# --------------------------------------------------------------------------- #


def test_parser_exposes_agent_sampling_overrides(rt):
    parser = rt.build_parser()
    base = ["--exp-id", "x", "--task-ids", "3"]
    assert parser.parse_args(base).agent_temperature is None
    assert parser.parse_args(base).agent_reasoning_effort is None

    args = parser.parse_args(
        base + ["--agent-temperature", "0.2", "--agent-reasoning-effort", "high"]
    )
    assert args.agent_temperature == 0.2
    assert args.agent_reasoning_effort == "high"

    # M1-6：K3 关闭 thinking 必须能传 none（旧枚举漏了它，Evaluator 被 argparse 挡住）
    none_args = parser.parse_args(base + ["--agent-reasoning-effort", "none"])
    assert none_args.agent_reasoning_effort == "none"


def test_agent_llm_args_override_only_when_given(rt):
    base = rt._agent_llm_args("anthropic/zai.glm-5", "http://gw")
    assert base == {"api_base": "http://gw"}  # 未显式传 ⇒ 不加 temperature/effort

    overridden = rt._agent_llm_args(
        "anthropic/zai.glm-5",
        "http://gw",
        temperature=0.2,
        reasoning_effort="high",
    )
    assert overridden == {"api_base": "http://gw", "temperature": 0.2, "reasoning_effort": "high"}

    # openai/* 走 A1 路由：base 补 /v1 + allow effort
    other = rt._agent_llm_args("openai/gpt-x", "http://gw", temperature=0.0)
    assert other == {
        "api_base": "http://gw/v1",
        "allowed_openai_params": ["reasoning_effort"],
        "temperature": 0.0,
    }


def test_gateway_api_base_is_per_provider(rt):
    # openai 路由：LiteLLM 拼 /chat/completions ⇒ base 必须以 /v1 结尾
    assert rt._gateway_api_base("openai/x", "http://gw") == "http://gw/v1"
    assert rt._gateway_api_base("openai/x", "http://gw/v1") == "http://gw/v1"
    assert rt._gateway_api_base("openai/x", "http://gw/v1/") == "http://gw/v1"
    # anthropic 路由：LiteLLM 拼 /v1/messages ⇒ base 不能带 /v1
    assert rt._gateway_api_base("anthropic/x", "http://gw/v1") == "http://gw"
    assert rt._gateway_api_base("anthropic/x", "http://gw") == "http://gw"
    # 非网关 provider / 无 base
    assert rt._gateway_api_base("gpt-4.1", "http://gw") is None
    assert rt._gateway_api_base("openai/x", None) is None


def test_gateway_args_openai_route_allows_reasoning_effort(rt):
    openai_args = rt._gateway_args("openai/global.moonshotai.kimi-k3", "http://gw")
    assert openai_args == {
        "api_base": "http://gw/v1",
        "allowed_openai_params": ["reasoning_effort"],
    }
    assert "drop_params" not in openai_args

    # anthropic 路由保持原样，不被 openai 的 allow 参数污染
    assert rt._gateway_args("anthropic/zai.glm-5", "http://gw/v1") == {"api_base": "http://gw"}
    # 无网关地址时什么都不加
    assert rt._gateway_args("openai/global.moonshotai.kimi-k3", None) == {}


def test_mixed_roles_share_api_base_but_get_provider_specific_paths(rt):
    """V2 场景：user=GLM-5(anthropic)、agent=K3(openai)，同一个 --api-base 两边都要对。"""
    api_base = "http://127.0.0.1:8787"
    user_args = rt._gateway_args("anthropic/zai.glm-5", api_base)
    agent_args = rt._agent_llm_args(
        "openai/global.moonshotai.kimi-k3", api_base, reasoning_effort="none"
    )
    assert user_args == {"api_base": "http://127.0.0.1:8787"}
    assert agent_args == {
        "api_base": "http://127.0.0.1:8787/v1",
        "allowed_openai_params": ["reasoning_effort"],
        "reasoning_effort": "none",
    }


def test_agent_llm_args_openai_route_forwards_effort_none(rt):
    args = rt._agent_llm_args(
        "openai/global.moonshotai.kimi-k3",
        "http://gw",
        reasoning_effort="none",
    )
    assert args["reasoning_effort"] == "none"
    assert args["allowed_openai_params"] == ["reasoning_effort"]
    assert args["api_base"] == "http://gw/v1"


def test_openai_route_key_only_uses_kare_gateway_key(rt, monkeypatch):
    # stale OPENAI_API_KEY + 正确 KARE_GATEWAY_KEY：必须用后者，覆盖前者（401 事故复盘）
    monkeypatch.setenv("OPENAI_API_KEY", "stale-key")
    monkeypatch.setenv("KARE_GATEWAY_KEY", "good-gateway-key")
    assert rt._ensure_openai_route_key("openai/x", "openai/x", "http://gw") == "env:KARE_GATEWAY_KEY"
    assert rt.os.environ["OPENAI_API_KEY"] == "good-gateway-key"
    # key 不进 llm_args
    assert "api_key" not in rt._gateway_args("openai/x", "http://gw")
    assert "api_key" not in rt._agent_llm_args("openai/x", "http://gw")

    # anthropic 路由不需要该 key
    assert rt._ensure_openai_route_key("anthropic/zai.glm-5", "anthropic/zai.glm-5", "http://gw") is None


def test_openai_route_rejects_missing_key_without_fallback(rt, monkeypatch):
    # 只有 stale/openai 或 judge 专用 key 时也必须拒绝，不回退
    monkeypatch.setenv("OPENAI_API_KEY", "stale-key")
    monkeypatch.setenv("RETAIL_LAB_JUDGE_API_KEY", "judge-key")
    monkeypatch.delenv("KARE_GATEWAY_KEY", raising=False)
    with pytest.raises(SystemExit, match="KARE_GATEWAY_KEY"):
        rt._ensure_openai_route_key("openai/global.moonshotai.kimi-k3", "openai/x", "http://gw")


def test_openai_route_rejects_unexpanded_placeholder(rt, monkeypatch):
    # Reviewer MAJOR-2：8787 401 事故就是把 [secret:...] 占位符当真 key 发出去
    for placeholder in ("[secret:KARE_GATEWAY_KEY]", "[secret:]"):
        monkeypatch.setenv("KARE_GATEWAY_KEY", placeholder)
        with pytest.raises(SystemExit, match="占位符"):
            rt._ensure_openai_route_key(
                "openai/global.moonshotai.kimi-k3", "openai/x", "http://gw"
            )


def test_openai_route_without_api_base_fails_closed(rt, monkeypatch):
    # Reviewer MAJOR-3：空 base 时 LiteLLM 会静默回退到公网 api.openai.com，
    # 并把网关口令当 Bearer 发出去；必须在本地 fail-closed。
    monkeypatch.setenv("KARE_GATEWAY_KEY", "good-gateway-key")
    for empty in (None, "", "   "):
        with pytest.raises(SystemExit, match="--api-base"):
            rt._ensure_openai_route_key("openai/global.moonshotai.kimi-k3", "openai/x", empty)


def test_none_effort_reaches_litellm_request_body(rt, monkeypatch):
    """CLI 的 none → _agent_llm_args → LiteLLM → 本地假网关的最终请求（$0、无外网）。

    覆盖 Reviewer MINOR「真实 URL 只有干跑、没有自动化集成测试」：
    openai/* base 必须落到 /v1/chat/completions，body 里 effort=none 且无 temperature。
    """
    import litellm

    captured: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("content-length", 0))
            captured["path"] = self.path
            captured["authorization"] = self.headers.get("authorization")
            captured["body"] = json.loads(self.rfile.read(length) or b"{}")
            payload = json.dumps(
                {
                    "id": "chatcmpl-test",
                    "object": "chat.completion",
                    "model": captured["body"].get("model"),
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": "ok"},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
                }
            ).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        api_base = f"http://127.0.0.1:{server.server_port}"
        monkeypatch.setenv("KARE_GATEWAY_KEY", "test-gateway-key")
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        assert rt._ensure_openai_route_key("openai/x", "openai/x", api_base) == "env:KARE_GATEWAY_KEY"

        cli = rt.build_parser().parse_args(
            ["--exp-id", "x", "--task-ids", "3", "--agent-reasoning-effort", "none"]
        )
        llm_args = rt._agent_llm_args(
            "openai/global.moonshotai.kimi-k3",
            api_base,
            reasoning_effort=cli.agent_reasoning_effort,
        )
        litellm.completion(
            model="openai/global.moonshotai.kimi-k3",
            messages=[{"role": "user", "content": "hi"}],
            max_tokens=8,
            **llm_args,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    assert captured["path"] == "/v1/chat/completions"
    assert captured["authorization"] == "Bearer test-gateway-key"
    assert captured["body"]["model"] == "global.moonshotai.kimi-k3"
    assert captured["body"]["reasoning_effort"] == "none"
    assert "temperature" not in captured["body"]
    assert "drop_params" not in captured["body"]


def test_frozen_records_effective_bases_and_key_source(rt, pricing, judge_on):
    task_set = rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json"
    frozen = _frozen_for_audit(
        rt,
        pricing,
        task_set,
        llm_agent="openai/global.moonshotai.kimi-k3",
        llm_user="anthropic/zai.glm-5",
        agent_api_base="http://127.0.0.1:8787/v1",
        user_api_base="http://127.0.0.1:8787",
        gateway_key_source="env:KARE_GATEWAY_KEY",
    )
    assert frozen["agent"]["api_base"] == "http://127.0.0.1:8787/v1"
    assert frozen["user_simulator"]["api_base"] == "http://127.0.0.1:8787"
    assert frozen["run"]["gateway_key_source"] == "env:KARE_GATEWAY_KEY"


def test_frozen_records_agent_sampling_and_workers(rt, pricing, judge_on):
    task_set = rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json"
    frozen = _frozen_for_audit(
        rt,
        pricing,
        task_set,
        agent_impl="llm_agent",
        llm_agent="gpt-4.1-2025-04-14",
        agent_temperature=0.0,
        agent_reasoning_effort="low",
    )
    assert frozen["agent"]["temperature"] == 0.0
    assert frozen["agent"]["reasoning_effort"] == "low"
    # 显式参数与上游默认集合不同（上游 agent 默认只有 temperature，没有 effort）⇒ 非默认
    assert frozen["agent"]["is_upstream_default"] is False
    assert frozen["run"]["workers"] == 0
    assert frozen["run"]["execution"] == "in-process sequential"


def test_spent_cny_ignores_missing_role_costs(rt):
    assert rt.spent_cny({"agent": 1.0, "judge": 0.5, "user_simulator": None}, 7.25) == pytest.approx(
        1.5 * 7.25
    )
    assert rt.spent_cny({"agent": None, "judge": None, "user_simulator": None}, 7.25) == 0.0


# --------------------------------------------------------------------------- #
# M1-6 复审 MAJOR-2：region / max_tokens / 网关 wire 证据
# --------------------------------------------------------------------------- #


def test_parser_exposes_max_tokens(rt):
    parser = rt.build_parser()
    base = ["--exp-id", "x", "--task-ids", "3"]
    assert parser.parse_args(base).agent_max_tokens is None
    assert parser.parse_args(base).user_max_tokens is None
    assert parser.parse_args(base).judge_max_tokens is None
    args = parser.parse_args(
        base
        + ["--agent-max-tokens", "4096", "--user-max-tokens", "512", "--judge-max-tokens", "1024"]
    )
    assert args.agent_max_tokens == 4096
    assert args.user_max_tokens == 512
    assert args.judge_max_tokens == 1024


def test_agent_llm_args_pass_max_tokens(rt):
    args = rt._agent_llm_args("openai/gpt-x", "http://gw", max_tokens=4096)
    assert args == {
        "api_base": "http://gw/v1",
        "allowed_openai_params": ["reasoning_effort"],
        "max_tokens": 4096,
    }
    user = rt._gateway_args("anthropic/zai.glm-5", "http://gw", max_tokens=512)
    assert user == {"api_base": "http://gw", "max_tokens": 512}


def test_gateway_headers_extract_only_kare_keys(rt):
    reply = SimpleNamespace(
        _response_headers={
            "x-kare-model": "global.moonshotai.kimi-k3",
            "x-kare-wire-sha256": "abc",
            "server": "kare",
        }
    )
    assert rt._gateway_headers(reply) == {
        "x-kare-model": "global.moonshotai.kimi-k3",
        "x-kare-wire-sha256": "abc",
    }
    assert rt._gateway_headers(SimpleNamespace()) is None


def test_message_records_attach_gateway_headers_per_actor(rt, pricing):
    # 任务开场 user 是静态注入（无 usage），只有后两条是真实模型消息。
    messages = [
        _message("user", "hi"),
        _message("assistant", "ok", usage={"prompt_tokens": 10, "completion_tokens": 2}),
        _message("user", "bye", usage={"prompt_tokens": 8, "completion_tokens": 3}),
    ]
    calls = [
        {"model": "openai/global.moonshotai.kimi-k3", "gateway": {"x-kare-wire-sha256": "a1"}},
        {"model": "anthropic/zai.glm-5", "gateway": {"x-kare-wire-sha256": "u1"}},
    ]
    records = rt.message_records(
        _run(messages, None),
        task_id="6",
        trial=0,
        pricing=pricing,
        gateway_calls=calls,
        agent_model="openai/global.moonshotai.kimi-k3",
        user_model="anthropic/zai.glm-5",
    )
    assert [r["gateway"] for r in records] == [None, {"x-kare-wire-sha256": "a1"}, {"x-kare-wire-sha256": "u1"}]


def test_message_records_static_opening_does_not_consume_gateway(rt, pricing):
    """Reviewer m01235：agent/user 同模型时，开场 user 不得抢走 agent 的头。"""
    messages = [
        _message("user", "task opening"),
        _message("assistant", "agent reply", usage={"prompt_tokens": 5, "completion_tokens": 1}),
        _message("user", "user reply", usage={"prompt_tokens": 6, "completion_tokens": 2}),
    ]
    calls = [
        {"model": "anthropic/zai.glm-5", "gateway": {"x-kare-wire-sha256": "AGENT-CALL"}},
        {"model": "anthropic/zai.glm-5", "gateway": {"x-kare-wire-sha256": "USER-CALL"}},
    ]
    records = rt.message_records(
        _run(messages, None),
        task_id="6",
        trial=0,
        pricing=pricing,
        gateway_calls=calls,
        agent_model="anthropic/zai.glm-5",
        user_model="anthropic/zai.glm-5",
    )
    assert [r["gateway"] for r in records] == [
        None,
        {"x-kare-wire-sha256": "AGENT-CALL"},
        {"x-kare-wire-sha256": "USER-CALL"},
    ]


def test_message_records_gateway_is_null_when_no_headers(rt, pricing):
    records = rt.message_records(
        _run([_message("assistant", "ok")], None), task_id="6", trial=0, pricing=pricing
    )
    assert records[0]["gateway"] is None


def test_frozen_records_region_and_max_tokens(rt, pricing, judge_on):
    frozen = rt.build_frozen(
        exp_id="unit-test",
        group="dry-run",
        mode="dry-run",
        task_ids=["6"],
        task_split="retail_50",
        task_set_path=rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json",
        seed=7,
        num_trials=1,
        max_steps=20,
        pricing=pricing,
        agent_impl="llm_agent",
        llm_agent="openai/global.moonshotai.kimi-k3",
        llm_user="anthropic/zai.glm-5",
        gateway_region={"region": "us-west-2", "source": "http://gw/health"},
        agent_max_tokens=4096,
        user_max_tokens=512,
    )
    assert frozen["agent"]["region"] == "us-west-2"
    assert frozen["agent"]["region_source"] == "http://gw/health"
    assert frozen["agent"]["max_tokens"] == 4096
    assert frozen["agent"]["max_tokens_source"] == "cli:--agent-max-tokens"
    assert frozen["user_simulator"]["max_tokens"] == 512
    assert frozen["user_simulator"]["max_tokens_source"] == "cli:--user-max-tokens"
    judge = frozen["judges"]["nl_assertions"]
    assert judge["region"] == "us-west-2"
    assert judge["max_tokens"] is None
    assert judge["max_tokens_source"] == "provider_default"


def test_judge_call_records_carry_gateway(rt, pricing):
    call = {
        "call_name": "nl_assertions",
        "prompt_sha256": "p",
        "system_prompt_sha256": "s",
        "requested_model": "anthropic/zai.glm-5",
        "api_base": "http://gw",
        "response_model": "zai.glm-5",
        "prompt_tokens": 10,
        "completion_tokens": 2,
        "temperature": None,
        "reasoning_effort": "low",
        "upstream_cost_usd": None,
        "generation_time_seconds": None,
        "gateway": {"x-kare-wire-sha256": "j1"},
    }
    records = rt.judge_call_records([call], task_id="6", trial=0, pricing=pricing)
    assert records[0]["gateway"] == {"x-kare-wire-sha256": "j1"}


def _serve(handler_cls):
    server = HTTPServer(("127.0.0.1", 0), handler_cls)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def test_gateway_header_capture_collects_then_restores(rt, monkeypatch):
    import litellm
    from http.server import BaseHTTPRequestHandler

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("content-length", 0))
            self.rfile.read(length)
            body = json.dumps(
                {
                    "id": "x",
                    "object": "chat.completion",
                    "created": 1,
                    "model": "m",
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": "ok"},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
                }
            ).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("x-kare-wire-sha256", "w1")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = _serve(Handler)
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    capture = rt._GatewayHeaderCapture()
    original = litellm.completion
    capture.install()
    try:
        litellm.completion(
            model="openai/m",
            api_base=f"http://127.0.0.1:{server.server_address[1]}/v1",
            messages=[{"role": "user", "content": "hi"}],
            reasoning_effort="none",
            allowed_openai_params=["reasoning_effort"],
        )
        calls = capture.drain()
    finally:
        capture.uninstall()
        server.shutdown()
        server.server_close()
    assert len(calls) == 1
    assert calls[0]["model"] == "openai/m"
    assert calls[0]["gateway"] == {"x-kare-wire-sha256": "w1"}
    # 复核 18 MINOR-1：失败 cell 也要能从 wrapper 拿到 usage 记账。
    assert calls[0]["usage"]["input_tokens"] == 1
    assert calls[0]["usage"]["output_tokens"] == 1
    assert litellm.completion is original


def test_gateway_region_reads_health(rt):
    from http.server import BaseHTTPRequestHandler

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            body = json.dumps({"ok": True, "region": "us-west-2", "model": "zai.glm-5"}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = _serve(Handler)
    try:
        region = rt._gateway_region(f"http://127.0.0.1:{server.server_address[1]}/v1")
    finally:
        server.shutdown()
        server.server_close()
    assert region["region"] == "us-west-2"
    assert region["source"].endswith("/health")


def test_gateway_capture_hooks_upstream_completion(rt, pricing, monkeypatch):
    """Reviewer m01205：必须经过上游 `tau2.utils.llm_utils.completion` 才算挂上。

    上游 `llm_utils.py:15` 是按值导入；只 patch `litellm.completion` 时
    `message.gateway` 会是 null。这里用真实 `LLMAgent.generate_next_message`
    走一遍上游调用链，断言捕获到 wire 头且 message 记录非 null。
    """
    from http.server import BaseHTTPRequestHandler

    from tau2.agent.llm_agent import LLMAgent
    from tau2.data_model.message import UserMessage

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("content-length", 0))
            self.rfile.read(length)
            body = json.dumps(
                {
                    "id": "x",
                    "object": "chat.completion",
                    "created": 1,
                    "model": "m",
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": "hello"},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4},
                }
            ).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("x-kare-wire-sha256", "w-upstream")
            self.send_header("x-kare-model", "m")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = _serve(Handler)
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    base = f"http://127.0.0.1:{server.server_address[1]}/v1"
    agent = LLMAgent(
        tools=[],
        domain_policy="policy",
        llm="openai/m",
        llm_args={
            "api_base": base,
            "reasoning_effort": "none",
            "allowed_openai_params": ["reasoning_effort"],
        },
    )
    state = agent.get_init_state()
    capture = rt._GatewayHeaderCapture()
    capture.install()
    try:
        reply, _state = agent.generate_next_message(
            UserMessage(role="user", content="hi"), state
        )
        calls = capture.drain()
    finally:
        capture.uninstall()
        server.shutdown()
        server.server_close()

    assert calls and calls[0]["gateway"]["x-kare-wire-sha256"] == "w-upstream"
    assert capture.last_gateway is None  # uninstall 后清空
    # 捕获器在 uninstall 前留给 judge 的 lookup 用的就是这一次的头
    records = rt.message_records(
        _run([reply], None),
        task_id="6",
        trial=0,
        pricing=pricing,
        gateway_calls=calls,
        agent_model="openai/m",
    )
    assert records[0]["gateway"]["x-kare-wire-sha256"] == "w-upstream"


def test_judge_record_call_uses_gateway_lookup(rt):
    """judge 收到的是 AssistantMessage（无 _response_headers），走注入的 lookup。"""
    from retail_lab import judge as judge_mod

    judge_mod.reset_calls()
    judge_mod.set_gateway_lookup(lambda: {"x-kare-wire-sha256": "j1"})
    try:
        reply = SimpleNamespace(
            raw_data={
                "model": "zai.glm-5",
                "usage": {
                    "prompt_tokens_details": {
                        "cached_tokens": 2,
                        "cache_write_tokens": 1,
                    }
                },
            },
            usage={"prompt_tokens": 3, "completion_tokens": 1},
            cost=None,
            generation_time_seconds=None,
            content="{}",
        )
        judge_mod._record_call(
            {"model": "anthropic/zai.glm-5", "messages": [], "call_name": "nl_assertions"},
            reply,
        )
        call = judge_mod.judge_calls()[-1]
        assert call["gateway"] == {"x-kare-wire-sha256": "j1"}
        assert call["cached_tokens"] == 2
        assert call["cache_write_tokens"] == 1
    finally:
        judge_mod.set_gateway_lookup(None)


def test_message_cost_accounts_cache_write_tokens(rt, pricing):
    # agent=K3：1000 input 中 200 cache read、300 cache write、500 uncached
    expected = (
        500 / 1e6 * 3.00 + 200 / 1e6 * 0.30 + 300 / 1e6 * 3.75 + 10 / 1e6 * 15.00
    )
    assert rt.message_cost(pricing, "agent", 1000, 10, 200, 300) == pytest.approx(expected)
    # cached + write 超过 input：先保 cached，write 截断，uncached 不为负
    expected_clamped = 700 / 1e6 * 0.30 + 300 / 1e6 * 3.75 + 1 / 1e6 * 15.00
    assert rt.message_cost(pricing, "agent", 1000, 1, 700, 500) == pytest.approx(
        expected_clamped
    )
    # 无 cache_write 单价时退回已知单价最大值（GLM-5 只有 input=1.00）
    assert rt.message_cost(pricing, "judge", 1000, 1, 0, 300) == pytest.approx(
        700 / 1e6 * 1.00 + 300 / 1e6 * 1.00 + 1 / 1e6 * 3.20
    )


def test_message_cost_accounts_cached_tokens_at_cache_read_price(rt, pricing):
    # agent=K3：1000 input 中 900 cached；cached 按 0.30，uncached 按 3.00
    expected = 100 / 1e6 * 3.00 + 900 / 1e6 * 0.30 + 10 / 1e6 * 15.00
    assert rt.message_cost(pricing, "agent", 1000, 10, 900) == pytest.approx(expected)
    # judge=GLM-5 没给 cache 单价 → 退回 input 全价（上界），不静默当 0
    expected_judge = 1000 / 1e6 * 1.00 + 10 / 1e6 * 3.20
    assert rt.message_cost(pricing, "judge", 1000, 10, 900) == pytest.approx(expected_judge)
    # cached 超过 input 时按 input 截断
    assert rt.message_cost(pricing, "agent", 100, 1, 500) == pytest.approx(
        100 / 1e6 * 0.30 + 1 / 1e6 * 15.00
    )


def test_missing_cache_price_falls_back_to_max_known_price(rt):
    pricing = {
        "version": "test",
        "roles": {"agent": {"model": "m"}},
        "models": {
            "m": {
                "input_per_1m": 1.0,
                "output_per_1m": 2.0,
                "cache_read_per_1m": 5.0,
            }
        },
    }
    # write 单价缺失 → 退回已知最大值 5.0（不是 input 1.0，因为 read 更贵）
    expected = 500 / 1e6 * 1.0 + 200 / 1e6 * 5.0 + 300 / 1e6 * 5.0
    assert rt.message_cost(pricing, "agent", 1000, 0, 200, 300) == pytest.approx(expected)


def _serve_once(handler_cls):
    server = HTTPServer(("127.0.0.1", 0), handler_cls)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def _stop(server, thread):
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def test_gateway_capture_agent_openai_nonstreaming_real_http(rt, monkeypatch):
    """agent 走 openai 路由：真实 HTTP 非流式响应头必须进 capture。"""
    import litellm

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("content-length", 0))
            self.rfile.read(length)
            body = json.dumps(
                {
                    "id": "chatcmpl-1",
                    "object": "chat.completion",
                    "model": "global.moonshotai.kimi-k3",
                    "choices": [
                        {"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}
                    ],
                    "usage": {"prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4},
                }
            ).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("x-kare-model", "global.moonshotai.kimi-k3")
            self.send_header("x-kare-wire-sha256", "agent-wire")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server, thread = _serve_once(Handler)
    capture = rt._GatewayHeaderCapture()
    capture.install()
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        args = rt._agent_llm_args(
            "openai/global.moonshotai.kimi-k3", base, reasoning_effort="none"
        )
        litellm.completion(
            model="openai/global.moonshotai.kimi-k3",
            messages=[{"role": "user", "content": "hi"}],
            max_tokens=8,
            **args,
        )
        calls = capture.drain()
    finally:
        capture.uninstall()
        _stop(server, thread)
    assert calls and calls[0]["gateway"]["x-kare-wire-sha256"] == "agent-wire"


def test_gateway_capture_user_anthropic_nonstreaming_real_http(rt):
    """user_simulator 走 anthropic 路由：transform_response 补回 raw headers。"""
    import litellm

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("content-length", 0))
            self.rfile.read(length)
            body = json.dumps(
                {
                    "id": "msg_1",
                    "type": "message",
                    "role": "assistant",
                    "model": "zai.glm-5",
                    "content": [{"type": "text", "text": "ok"}],
                    "stop_reason": "end_turn",
                    "usage": {"input_tokens": 3, "output_tokens": 1},
                }
            ).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("x-kare-model", "zai.glm-5")
            self.send_header("x-kare-wire-sha256", "user-wire")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server, thread = _serve_once(Handler)
    capture = rt._GatewayHeaderCapture()
    capture.install()
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        reply = litellm.completion(
            model="anthropic/zai.glm-5",
            messages=[{"role": "user", "content": "hi"}],
            api_base=base,
            api_key="k",
            max_tokens=8,
        )
        calls = capture.drain()
        assert reply._response_headers["x-kare-wire-sha256"] == "user-wire"
    finally:
        capture.uninstall()
        _stop(server, thread)
    assert calls and calls[0]["gateway"]["x-kare-wire-sha256"] == "user-wire"


def test_gateway_capture_judge_anthropic_nonstreaming_real_http(rt):
    """judge 真实非流式调用：_record_call 从 reply._response_headers 取到网关 4 头。"""
    import litellm
    from retail_lab import judge as judge_mod

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("content-length", 0))
            self.rfile.read(length)
            body = json.dumps(
                {
                    "id": "msg_2",
                    "type": "message",
                    "role": "assistant",
                    "model": "zai.glm-5",
                    "content": [{"type": "text", "text": "{\"met\": true}"}],
                    "stop_reason": "end_turn",
                    "usage": {"input_tokens": 5, "output_tokens": 2},
                }
            ).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("x-kare-model", "zai.glm-5")
            self.send_header("x-kare-wire-sha256", "judge-wire")
            self.send_header("x-kare-reasoning-effort", "low")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server, thread = _serve_once(Handler)
    capture = rt._GatewayHeaderCapture()
    capture.install()
    judge_mod.reset_calls()
    judge_mod.set_gateway_lookup(None)
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        kwargs = {
            "model": "anthropic/zai.glm-5",
            "messages": [{"role": "user", "content": "judge"}],
            "api_base": base,
            "api_key": "k",
            "max_tokens": 8,
            "call_name": "nl_assertions",
        }
        reply = litellm.completion(**kwargs)
        judge_mod._record_call(kwargs, reply)
        call = judge_mod.judge_calls()[-1]
    finally:
        capture.uninstall()
        judge_mod.reset_calls()
        _stop(server, thread)
    assert call["gateway"]["x-kare-wire-sha256"] == "judge-wire"
    assert call["gateway"]["x-kare-reasoning-effort"] == "low"


def test_gateway_capture_uninstall_restores_anthropic_transform(rt):
    """MINOR-1：uninstall 必须恢复 transform_response，重复 install 不嵌套。"""
    from litellm.llms.anthropic.chat.transformation import AnthropicConfig

    original = AnthropicConfig.transform_response
    capture = rt._GatewayHeaderCapture()
    try:
        capture.install()
        assert AnthropicConfig.transform_response is not original
        capture.uninstall()
        assert AnthropicConfig.transform_response is original
        # 第二次 install/uninstall 也必须回到原始实现，而不是包住上一次的 wrapper
        capture.install()
        capture.uninstall()
        assert AnthropicConfig.transform_response is original
    finally:
        capture.uninstall()


def test_gateway_capture_judge_assistant_message_end_to_end_real_http(rt):
    """MINOR-2：judge 真实路径收到 AssistantMessage（无 _response_headers），走 last_gateway。"""
    import litellm
    from retail_lab import judge as judge_mod
    from tau2.data_model.message import AssistantMessage

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("content-length", 0))
            self.rfile.read(length)
            body = json.dumps(
                {
                    "id": "msg_3",
                    "type": "message",
                    "role": "assistant",
                    "model": "zai.glm-5",
                    "content": [{"type": "text", "text": "{\"met\": true}"}],
                    "stop_reason": "end_turn",
                    "usage": {"input_tokens": 5, "output_tokens": 2},
                }
            ).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("x-kare-wire-sha256", "judge-e2e-wire")
            self.send_header("x-kare-model", "zai.glm-5")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server, thread = _serve_once(Handler)
    capture = rt._GatewayHeaderCapture()
    capture.install()
    judge_mod.reset_calls()
    # main 的接线方式：judge 收到 AssistantMessage，lookup 取最近一次网关响应头
    judge_mod.set_gateway_lookup(lambda: capture.last_gateway)
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        litellm.completion(
            model="anthropic/zai.glm-5",
            messages=[{"role": "user", "content": "judge"}],
            api_base=base,
            api_key="k",
            max_tokens=8,
        )
        # 真实上游 judge 收到的是 AssistantMessage，不是 ModelResponse
        reply = AssistantMessage(role="assistant", content="{}")
        assert not hasattr(reply, "_response_headers")
        judge_mod._record_call(
            {"model": "anthropic/zai.glm-5", "messages": [], "call_name": "nl_assertions"},
            reply,
        )
        call = judge_mod.judge_calls()[-1]
    finally:
        capture.uninstall()
        judge_mod.reset_calls()
        _stop(server, thread)
    assert call["gateway"]["x-kare-wire-sha256"] == "judge-e2e-wire"


def test_merge_gateway_headers_keeps_existing_headers(rt):
    """MINOR-3：已有头（如限流）时也要合并 wire 头，而不是跳过。"""
    reply = SimpleNamespace(
        _response_headers={"x-ratelimit-remaining": "9", "x-kare-wire-sha256": "old"}
    )
    rt._merge_gateway_headers(
        reply,
        {
            "x-ratelimit-remaining": "9",
            "x-kare-wire-sha256": "new",
            "x-kare-model": "m",
            "X-Kare-Reasoning-Effort": "low",
            "content-type": "application/json",
        },
    )
    assert reply._response_headers["x-kare-wire-sha256"] == "new"
    assert reply._response_headers["x-kare-model"] == "m"
    assert reply._response_headers["x-ratelimit-remaining"] == "9"
    assert reply._response_headers["x-kare-reasoning-effort"] == "low"
    assert "content-type" not in reply._response_headers


def test_gateway_headers_accept_anthropic_llm_provider_prefix(rt):
    reply = SimpleNamespace(
        _response_headers={
            "llm_provider-x-kare-wire-sha256": "w1",
            "llm_provider-x-kare-model": "zai.glm-5",
        }
    )
    assert rt._gateway_headers(reply) == {
        "x-kare-wire-sha256": "w1",
        "x-kare-model": "zai.glm-5",
    }


def test_judge_headers_accept_llm_provider_prefix():
    from retail_lab import judge as judge_mod

    reply = SimpleNamespace(
        _response_headers={"llm_provider-x-kare-wire-sha256": "jw"}
    )
    assert judge_mod._gateway_headers(reply) == {"x-kare-wire-sha256": "jw"}


def test_frozen_records_judge_max_tokens(rt, pricing, judge_on):
    task_set = rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json"
    frozen = _frozen_for_audit(rt, pricing, task_set, judge_max_tokens=1024)
    judge_record = frozen["judges"]["nl_assertions"]
    assert judge_record["max_tokens"] == 1024
    assert judge_record["max_tokens_source"] == "cli:--judge-max-tokens"


def test_judge_call_record_carries_max_tokens(rt, pricing):
    records = rt.judge_call_records(
        [
            {
                "requested_model": "anthropic/zai.glm-5",
                "prompt_tokens": 10,
                "completion_tokens": 2,
                "max_tokens": 1024,
            }
        ],
        task_id="3",
        trial=0,
        pricing=pricing,
    )
    assert records[0]["max_tokens"] == 1024


def test_frozen_records_judge_retry_policy(rt, pricing, judge_on):
    """Reviewer ceb6941 ⑤：frozen 记 patch sha 与 is_upstream_default=false。"""
    task_set = rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json"
    frozen = _frozen_for_audit(rt, pricing, task_set)

    judge_block = frozen["judges"]["nl_assertions"]
    policy = judge_block["retry_policy"]
    assert policy["max_retries"] == 1
    assert policy["retry_on"] == "json_parse_error_only"
    assert policy["is_upstream_default"] is False
    assert len(policy["patch_sha256"]) == 64
    assert judge_block["is_upstream_default"] is False


def test_run_end_counts_judge_json_error_as_not_evaluated(rt):
    """Reviewer ceb6941 ④：二次非法 JSON 的 task 记 not_evaluated，不得计 scored。"""
    error = {
        "record_kind": "error",
        "kind": "judge_error",
        "termination_reason": "judge_json_invalid",
        "task_id": "3",
        "trial": 0,
        "message": "judge JSON 解析失败（重试一次后仍失败）：Expecting value",
    }
    end = rt.make_run_end(
        records=[error],
        pricing={"version": "test-1"},
        cost_by_role={"agent": None, "user_simulator": None, "judge": None},
        tokens_by_role={"agent": None, "user_simulator": None, "judge": None},
    )
    assert end["n_scored"] == 0
    assert end["n_not_evaluated"] == 1
    assert end["n_infra_error"] == 0
    assert end["n_judge_errors"] == 1
    assert end["n_judge_retries"] == 0
    assert end["n_judge_calls"] == 0
    assert end["n_simulations"] == 1
    assert end["aborted"] is False


def test_append_partial_writes_jsonl_with_run_id(rt, tmp_path):
    path = tmp_path / "trace.partial.jsonl"
    with path.open("w", encoding="utf-8") as fh:
        rt._append_partial(fh, [{"record_kind": "run_meta"}, {"record_kind": "message"}], "rid-1")

    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [line["record_kind"] for line in lines] == ["run_meta", "message"]
    assert all(line["run_id"] == "rid-1" for line in lines)


def test_interrupt_persists_aborted_trace(rt, monkeypatch, tmp_path):
    """Reviewer ceb6941：异常/中止时 finally 也要 seal 出 aborted trace，不留半截。"""
    from types import SimpleNamespace

    out = tmp_path / "out"
    frozen_path = out / "frozen.json"
    calls = {"n": 0}

    def fake_build_frozen(**kwargs):
        frozen_path.parent.mkdir(parents=True, exist_ok=True)
        frozen_path.write_text(
            json.dumps({"frozen": {"run": {"exp_id": "x"}}, "frozen_sha256": "f"}), encoding="utf-8"
        )
        return {"run": {"exp_id": "x"}}

    def fake_run_simulation(orchestrator):
        calls["n"] += 1
        if calls["n"] >= 2:
            raise KeyboardInterrupt("signal 15")
        return SimpleNamespace(messages=[], reward_info=None, termination_reason="user_stop")

    monkeypatch.setattr(rt, "ensure_locked", lambda: None)
    monkeypatch.setattr(rt, "_check_subset", lambda *a, **k: None)
    monkeypatch.setattr(rt, "load_pricing", lambda: {"version": "x", "models": {}})
    monkeypatch.setattr(judge_mod, "apply_judge_override", lambda *a, **k: {})
    monkeypatch.setattr(judge_mod, "require_judge_override", lambda: None)
    monkeypatch.setattr(judge_mod, "judge_calls", lambda: [])
    monkeypatch.setattr(rt, "enforce_pricing_coverage", lambda *a, **k: None)
    monkeypatch.setattr(rt, "build_frozen", fake_build_frozen)
    monkeypatch.setattr(
        rt,
        "make_run_meta",
        lambda **k: {
            "record_kind": "run_meta",
            "schema_version": "m0-4/1",
            "run_id": k["run_id"],
            "exp_id": "abort-test",
            "group": "g",
            "mode": "experiment",
            "data_source": "upstream",
            "created_at": "2026-11-26T00:00:00Z",
            "upstream_commit": "x",
            "upstream_version": "x",
            "task_split": "retail_50",
            "task_ids": ["6", "46"],
            "seed": 20261124,
            "num_trials": 1,
            "max_steps": 200,
            "trace_sha256": "",
            "frozen_sha256": "f",
        },
    )
    import tau2.runner.build as tau2_build

    monkeypatch.setattr(
        tau2_build, "build_text_orchestrator", lambda *a, **k: SimpleNamespace(environment=None)
    )
    import tau2.runner.simulation as tau2_sim

    monkeypatch.setattr(tau2_sim, "run_simulation", fake_run_simulation)
    monkeypatch.setattr(rt, "message_records", lambda *a, **k: [])
    monkeypatch.setattr(rt, "assertion_records", lambda *a, **k: ([], []))
    monkeypatch.setattr(rt, "reward_record", lambda *a, **k: None)
    monkeypatch.setattr(rt, "_termination_value", lambda run: "user_stop")
    monkeypatch.setattr(trace_mod, "validate_trace", lambda *a, **k: {"n_records": 3, "run_id": "r", "trace_sha256": "t"})

    code = rt.main(
        [
            "--exp-id",
            "abort-test",
            "--group",
            "g",
            "--task-ids",
            "6",
            "46",
            "--allow-partial",
            "--output",
            str(out),
        ]
    )

    assert code == 4
    lines = [
        json.loads(line)
        for line in (out / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert lines[-1]["record_kind"] == "run_end"
    assert lines[-1]["aborted"] is True
    assert "signal 15" in lines[-1]["abort_reason"]
    assert (out / "ABORTED.txt").exists()
    assert not (out / "trace.partial.jsonl").exists()


def test_sigterm_handler_translates_to_keyboardinterrupt():
    """复核 18 MINOR-3：子进程真实 SIGTERM，验证 handler 把信号转成 KeyboardInterrupt。"""
    code = (
        "import os, signal, sys\n"
        "sys.path.insert(0, 'scripts')\n"
        "import run_trace as rt\n"
        "rt._install_abort_signals()\n"
        "os.kill(os.getpid(), signal.SIGTERM)\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )
    assert proc.returncode != 0
    assert "KeyboardInterrupt" in proc.stderr
    assert "signal 15" in proc.stderr


def test_failed_cell_usage_is_sliced_attributed_and_accumulated(rt, pricing):
    """复核 18 MINOR-1 / 复核 19 MINOR-1：失败 cell 的 agent/user 用量端到端记账。"""
    agent_model, user_model = "openai/agent-m", "anthropic/user-m"
    gateway_calls = [
        {"model": agent_model, "usage": {"input_tokens": 100, "output_tokens": 50}},
        {"model": agent_model, "usage": {"input_tokens": 100, "output_tokens": 50}},
        {"model": user_model, "usage": {"input_tokens": 200, "output_tokens": 20}},
        # judge 与 user 同模型：靠尾部长度切片，不能让 judge 记到 user 上。
        {"model": user_model, "usage": {"input_tokens": 900, "output_tokens": 90}},
    ]
    judge_calls = [{"json_valid": False}]
    agent_user_calls = gateway_calls[: -len(judge_calls)]
    failed_messages = []
    for call in agent_user_calls:
        role = rt._role_of_model(
            call["model"], agent_model=agent_model, user_model=user_model
        )
        assert role is not None
        usage = call["usage"]
        failed_messages.append(
            {
                "actor": role,
                "usage": usage,
                "cost_usd": rt.message_cost(
                    pricing,
                    role,
                    usage["input_tokens"],
                    usage["output_tokens"],
                ),
            }
        )
    tokens = {"agent": None, "user_simulator": None, "judge": None}
    costs = {"agent": None, "user_simulator": None, "judge": None}
    rt._accumulate(tokens, costs, failed_messages, [])
    assert tokens["agent"]["input_tokens"] == 200
    assert tokens["agent"]["output_tokens"] == 100
    assert tokens["user_simulator"]["input_tokens"] == 200
    assert costs["agent"] == pytest.approx(
        rt.message_cost(pricing, "agent", 200, 100)
    )
    assert costs["user_simulator"] == pytest.approx(
        rt.message_cost(pricing, "user_simulator", 200, 20)
    )
    assert tokens["judge"] is None


# --------------------------------------------------------------------------- #
# 复核 51-2：跨组聚合预算闸门（--batch-plan）
# --------------------------------------------------------------------------- #


def _loo_plan(rt):
    """M2-6 实际两组 cap（¥29.0/¥32.4 按 fx 折算）刚好复现 51-2 的超批场景。"""
    rate = float(rt.load_fx()["fx_cny_per_usd"])
    return {
        "batch_id": "m2-6-loo",
        "total_cap_usd": 7.6,
        "groups": {
            "B4_minus_dynamic_context": round(29.0 / rate, 2),
            "B4_minus_skills": round(32.4 / rate, 2),
        },
    }


def test_batch_plan_rejects_sum_of_group_caps_above_total(rt):
    plan = _loo_plan(rt)
    assert sum(plan["groups"].values()) == pytest.approx(8.47)
    with pytest.raises(rt.BatchBudgetError, match="各组 cap 之和 \\$8.4700 > 总 cap \\$7.6000"):
        rt.validate_batch_plan(plan, group="B4_minus_dynamic_context", run_cap_usd=4.0)


def test_batch_plan_accepts_within_total_and_records_caps(rt):
    plan = _loo_plan(rt)
    plan["total_cap_usd"] = 8.47
    record = rt.validate_batch_plan(plan, group="B4_minus_skills", run_cap_usd=4.47)
    assert record["batch_id"] == "m2-6-loo"
    assert record["total_cap_usd"] == pytest.approx(8.47)
    assert record["per_group_caps"]["B4_minus_skills"] == pytest.approx(4.47)
    assert record["sum_group_caps_usd"] == pytest.approx(8.47)
    assert record["current_group"] == "B4_minus_skills"
    assert record["check"]["ok"] is True


def test_batch_plan_rejects_unknown_group_run_cap_and_bad_values(rt):
    plan = _loo_plan(rt)
    plan["total_cap_usd"] = 8.47
    with pytest.raises(rt.BatchBudgetError, match="不在 batch plan"):
        rt.validate_batch_plan(plan, group="B4", run_cap_usd=None)
    with pytest.raises(rt.BatchBudgetError, match="本次 run 的 cap"):
        rt.validate_batch_plan(plan, group="B4_minus_skills", run_cap_usd=4.48)
    with pytest.raises(rt.BatchBudgetError, match="total_cap_usd 必须是正数"):
        rt.validate_batch_plan({**plan, "total_cap_usd": 0}, group="B4_minus_skills", run_cap_usd=None)
    with pytest.raises(rt.BatchBudgetError, match="cap 必须是正数"):
        rt.validate_batch_plan(
            {**plan, "groups": {"B4_minus_skills": -1.0}},
            group="B4_minus_skills",
            run_cap_usd=None,
        )


def test_batch_ledger_accumulates_and_is_idempotent(rt, tmp_path):
    ledger_path = tmp_path / "plan.ledger.json"
    rt.record_batch_run(
        ledger_path, batch_id="b", group="g1", run_id="r1", spent_usd=3.1234, trace_sha256="aa"
    )
    assert rt.prior_spent_usd(rt.load_batch_ledger(ledger_path)) == pytest.approx(3.1234)
    rt.record_batch_run(
        ledger_path, batch_id="b", group="g2", run_id="r2", spent_usd=4.0, trace_sha256="bb"
    )
    assert rt.prior_spent_usd(rt.load_batch_ledger(ledger_path)) == pytest.approx(7.1234)
    # 同一 run_id 重写不重复累加
    rt.record_batch_run(
        ledger_path, batch_id="b", group="g2", run_id="r2", spent_usd=4.0, trace_sha256="bb"
    )
    ledger = rt.load_batch_ledger(ledger_path)
    assert len(ledger["runs"]) == 2
    assert rt.prior_spent_usd(ledger) == pytest.approx(7.1234)
    with pytest.raises(rt.BatchBudgetError, match="不一致"):
        rt.record_batch_run(
            ledger_path, batch_id="other", group="g3", run_id="r3", spent_usd=0.1, trace_sha256=None
        )


def test_batch_ledger_rejects_entries_without_numeric_spend(rt):
    with pytest.raises(rt.BatchBudgetError, match="spent_usd"):
        rt.prior_spent_usd({"runs": [{"run_id": "r1", "spent_usd": None}]})


def test_budget_stop_reason_single_cap_precedes_batch_and_batch_uses_prior(rt):
    # 单组上限先判：¥7.25 ≈ $1.0，花 ¥7.30 即 single
    assert (
        rt.budget_stop_reason(
            spent_cny_value=7.30,
            cap_cny=7.25,
            batch_total_cap_usd=7.6,
            batch_prior_usd=0.0,
            fx_cny_per_usd=7.25,
        )
        == "single"
    )
    # 单组 cap $5.0（¥36.25）未超；台账已花 $3.1234，本次再花 $4.48 ⇒ 累计 $7.6034 > $7.6
    assert (
        rt.budget_stop_reason(
            spent_cny_value=4.48 * 7.25,
            cap_cny=36.25,
            batch_total_cap_usd=7.6,
            batch_prior_usd=3.1234,
            fx_cny_per_usd=7.25,
        )
        == "batch"
    )
    # 累计仍在总 cap 内 ⇒ 不停
    assert (
        rt.budget_stop_reason(
            spent_cny_value=4.40 * 7.25,
            cap_cny=36.25,
            batch_total_cap_usd=7.6,
            batch_prior_usd=3.1234,
            fx_cny_per_usd=7.25,
        )
        is None
    )
    # 没有聚合上限时只看单组 cap
    assert (
        rt.budget_stop_reason(
            spent_cny_value=100.0,
            cap_cny=None,
            batch_total_cap_usd=None,
            batch_prior_usd=0.0,
            fx_cny_per_usd=7.25,
        )
        is None
    )


def test_main_stops_when_batch_cumulative_exceeds_total(rt, monkeypatch, tmp_path):
    """累计超总 cap：写完已跑 cell 后优雅停，退出码 3，BUDGET_EXCEEDED 用批次口径。

    用假成本（每 cell $2.5）驱动，不调任何模型；台账已花 $3.1234，
    第二格后累计 $8.1234 > $7.6，而单组 cap $5.0 未超 ⇒ 只有聚合闸门能停住。
    """
    from types import SimpleNamespace

    out = tmp_path / "out"
    frozen_path = out / "frozen.json"

    def fake_build_frozen(**kwargs):
        frozen_path.parent.mkdir(parents=True, exist_ok=True)
        frozen_path.write_text(
            json.dumps({"frozen": {"run": {"exp_id": "x"}}, "frozen_sha256": "f"}), encoding="utf-8"
        )
        return {"run": {"exp_id": "x"}}

    def fake_accumulate(tokens, costs, messages, calls):
        costs["agent"] = (costs["agent"] or 0.0) + 2.5  # 假成本：每 cell $2.5

    monkeypatch.setattr(rt, "ensure_locked", lambda: None)
    monkeypatch.setattr(rt, "_check_subset", lambda *a, **k: None)
    monkeypatch.setattr(rt, "load_pricing", lambda: {"version": "x", "models": {}})
    monkeypatch.setattr(judge_mod, "apply_judge_override", lambda *a, **k: {})
    monkeypatch.setattr(judge_mod, "require_judge_override", lambda: None)
    monkeypatch.setattr(judge_mod, "judge_calls", lambda: [])
    monkeypatch.setattr(rt, "enforce_pricing_coverage", lambda *a, **k: None)
    monkeypatch.setattr(rt, "build_frozen", fake_build_frozen)
    monkeypatch.setattr(rt, "_accumulate", fake_accumulate)
    monkeypatch.setattr(
        rt,
        "make_run_meta",
        lambda **k: {
            "record_kind": "run_meta",
            "schema_version": "m0-4/1",
            "run_id": k["run_id"],
            "exp_id": "batch-stop-test",
            "group": "g",
            "mode": "experiment",
            "data_source": "upstream",
            "created_at": "2026-11-26T00:00:00Z",
            "upstream_commit": "x",
            "upstream_version": "x",
            "task_split": "retail_50",
            "task_ids": ["6", "46"],
            "seed": 20261124,
            "num_trials": 1,
            "max_steps": 200,
            "trace_sha256": "",
            "frozen_sha256": "f",
        },
    )
    import tau2.runner.build as tau2_build

    monkeypatch.setattr(
        tau2_build, "build_text_orchestrator", lambda *a, **k: SimpleNamespace(environment=None)
    )
    import tau2.runner.simulation as tau2_sim

    def fake_run_simulation(orchestrator):
        return SimpleNamespace(messages=[], reward_info=None, termination_reason="user_stop")

    monkeypatch.setattr(tau2_sim, "run_simulation", fake_run_simulation)
    monkeypatch.setattr(rt, "message_records", lambda *a, **k: [])
    monkeypatch.setattr(rt, "assertion_records", lambda *a, **k: ([], []))
    monkeypatch.setattr(rt, "reward_record", lambda *a, **k: None)
    monkeypatch.setattr(rt, "_termination_value", lambda run: "user_stop")
    monkeypatch.setattr(
        trace_mod,
        "validate_trace",
        lambda *a, **k: {"n_records": 3, "run_id": "r", "trace_sha256": "t"},
    )

    plan = tmp_path / "plan.yaml"
    plan.write_text(
        "batch_id: b\ntotal_cap_usd: 7.6\ngroups:\n  g: 5.0\n  h: 2.6\n",
        encoding="utf-8",
    )
    ledger_path = plan.with_suffix(".ledger.json")
    rt.record_batch_run(
        ledger_path, batch_id="b", group="prev", run_id="prior", spent_usd=3.1234, trace_sha256=None
    )

    code = rt.main(
        [
            "--exp-id",
            "batch-stop-test",
            "--group",
            "g",
            "--task-ids",
            "6",
            "46",
            "--allow-partial",
            "--batch-plan",
            str(plan),
            "--budget-cap-cny",
            "36.25",
            "--output",
            str(out),
        ]
    )

    assert code == 3
    marker = (out / "BUDGET_EXCEEDED.txt").read_text(encoding="utf-8")
    assert "批次累计已花 $8.1234" in marker
    assert "总 cap $7.6000" in marker
    # 已跑完的两格都保留，且台账把本次 run 的实际花费记上
    lines = [
        json.loads(line)
        for line in (out / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert lines[-1]["record_kind"] == "run_end"
    led = rt.load_batch_ledger(ledger_path)
    assert rt.prior_spent_usd(led) == pytest.approx(8.1234)


def test_frozen_records_batch_budget_block(rt, pricing, judge_on):
    task_set = rt.UPSTREAM_DIR / "data" / "tau2" / "domains" / "retail" / "tasks.json"
    batch = {
        "batch_id": "m2-6-loo",
        "total_cap_usd": 8.47,
        "per_group_caps": {"B4_minus_dynamic_context": 4.0, "B4_minus_skills": 4.47},
        "sum_group_caps_usd": 8.47,
        "current_group": "B4_minus_skills",
        "current_group_cap_usd": 4.47,
        "prior_spent_usd": 3.1234,
        "remaining_total_cap_usd": 5.3466,
        "check": {"ok": True, "rule": "sum(per_group_caps) <= total_cap_usd"},
    }
    frozen = _frozen_for_audit(
        rt, pricing, task_set, fx=rt.load_fx(), cap_cny=32.4, approved_by="user", batch_budget=batch
    )
    block = frozen["budget"]["batch"]
    assert block["batch_id"] == "m2-6-loo"
    assert block["total_cap_usd"] == pytest.approx(8.47)
    assert block["per_group_caps"] == {"B4_minus_dynamic_context": 4.0, "B4_minus_skills": 4.47}
    assert block["prior_spent_usd"] == pytest.approx(3.1234)
    assert frozen["budget"]["cap_amount"] == pytest.approx(32.4)

    bare = _frozen_for_audit(rt, pricing, task_set, fx=rt.load_fx())
    assert "batch" not in bare["budget"]


def test_cli_batch_plan_rejects_caps_above_total_before_any_run(rt, judge_on, monkeypatch, tmp_path):
    monkeypatch.setattr(rt, "ensure_locked", lambda: None)
    plan = tmp_path / "plan.yaml"
    plan.write_text(
        "batch_id: m2-6-loo\ntotal_cap_usd: 7.6\ngroups:\n"
        "  g: 4.0\n  h: 4.47\n",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    with pytest.raises(SystemExit) as exc:
        rt.main(
            [
                "--exp-id",
                "batch-reject",
                "--group",
                "g",
                "--task-ids",
                "6",
                "--allow-partial",
                "--llm-agent",
                "openai/global.moonshotai.kimi-k3",
                "--batch-plan",
                str(plan),
                "--output",
                str(out),
            ]
        )
    assert exc.value.code == 2
    assert not out.exists()  # 拒绝发生在创建 run 产物之前
