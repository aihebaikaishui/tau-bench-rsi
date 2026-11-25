"""Tier③ dry-run 预算护栏回归：必须使用调用方传入的 --cap-usd。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_module():
    path = REPO_ROOT / "experiments/m1-3/replay_tiers.py"
    spec = importlib.util.spec_from_file_location("replay_tiers_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_dry_run_cap_uses_requested_cap_not_default():
    mod = _load_module()
    plans = [{"n_assertions": 2, "system_prompt_sha256": "a" * 64, "prompt_sha_match": True}]
    judge_records = [{"cost_usd": 0.25}]

    low = mod.tier3_plan_report(plans, judge_records, None, 0.10, False)
    assert low["estimated_cost_usd"] == 0.25
    assert low["cap_usd"] == 0.10
    assert low["cap_ok"] is False

    ok = mod.tier3_plan_report(plans, judge_records, None, 0.54, False)
    assert ok["cap_usd"] == 0.54
    assert ok["cap_ok"] is True
