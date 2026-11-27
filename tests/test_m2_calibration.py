"""M2-3 标定配置冻结锚点。

`configs/m2/calibration.yaml` 是标定前的只读快照。本测试保证：
1) 实际模块/组/技能/价目/汇率文件与快照逐字节一致；
2) 标定只使用 Dev 任务，且不碰 Test/Holdout；
3) B4 的 7 个模块与组级 enforce 选项没有被静默改掉；
4) 标定计划、预算与价目版本互相一致。
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(rel: str) -> dict:
    with (ROOT / rel).open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def _config_sha(modules: str, groups: str, skills: str) -> str:
    payload = json.dumps(
        {
            "modules_sha256": modules,
            "groups_sha256": groups,
            "skills_sha256": skills,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def test_m2_3_calibration_config_is_frozen() -> None:
    lock = _load("configs/m2/calibration.yaml")
    assert lock["status"] == "FROZEN"
    assert lock["run"]["group"] == "B4"
    assert lock["run"]["tasks"] == ["0", "2", "3", "4", "5"]

    configs = lock["configs"]
    for key in ("modules", "groups", "skills", "pricing", "fx"):
        path = configs[f"{key}_path"]
        assert _sha256(ROOT / path) == configs[f"{key}_sha256"], f"{key} 配置已漂移"
    assert _config_sha(
        configs["modules_sha256"],
        configs["groups_sha256"],
        configs["skills_sha256"],
    ) == configs["config_sha256"]

    modules = _load("configs/m2/modules.yaml")["modules"]
    groups = _load("configs/m2/groups.yaml")
    assert groups["groups"]["B4"] == [
        "dynamic_context",
        "skills",
        "rag",
        "tool_routing",
        "state_tracking",
        "policy_guard",
        "self_check",
    ]
    assert set(groups["group_options"]["B4"]) == {"policy_guard", "self_check"}
    assert groups["group_options"]["B4"]["policy_guard"]["enforce"] is True
    assert groups["group_options"]["B4"]["self_check"]["enforce"] is True
    assert set(groups["groups"]["B4"]) == set(modules)

    splits = {
        role: set(_load(f"data/splits/retail50/{role}.json")["task_ids"])
        for role in ("dev", "regression", "test", "holdout")
    }
    tasks = set(lock["run"]["tasks"])
    assert tasks <= splits["dev"]
    assert tasks.isdisjoint(splits["test"])
    assert tasks.isdisjoint(splits["holdout"])

    plan = json.loads((ROOT / lock["plan"]).read_text(encoding="utf-8"))
    assert [str(t["task_id"]) for t in plan["tasks"]] == lock["run"]["tasks"]
    assert plan["arm"] == lock["run"]["group"]
    assert plan["run"]["num_trials"] == lock["run"]["num_trials"]
    assert plan["run"]["pricing_version"] == configs["pricing_version"]

    pricing = _load("configs/pricing.yaml")
    assert pricing["version"] == configs["pricing_version"]
    assert pricing["roles"]["agent"]["model"] == "global.moonshotai.kimi-k3"
    assert pricing["roles"]["user_simulator"]["model"] == "zai.glm-5"
    assert pricing["roles"]["judge"]["model"] == "zai.glm-5"

    budget = lock["budget"]
    assert math.isclose(
        budget["m2_2_spent_usd"], 0.6569489 + 0.0775119, rel_tol=0, abs_tol=1e-9
    )
    assert math.isclose(
        budget["remaining_after_m2_2_usd"],
        budget["m2_3_total_cap_usd"] - budget["m2_2_spent_usd"],
        abs_tol=1e-9,
    )
    assert budget["calibration_stop_rule_usd"] <= budget["remaining_after_m2_2_usd"]
    assert budget["calibration_stop_rule_usd"] < budget["calibration_cli_cap_usd"]
