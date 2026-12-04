"""P4 付费工程项：paired_keys B4 正式链路侧配方（M4_ARCH_PLAN §1.4 定稿）。

input_sha256 = _history_sha 语义（消息前缀 canonical sha，trace_v2.py:414），
不用 DSH 的 build_task_text；model_config_sha = 模型配置 canonical JSON
sha（不含密钥）。冻结清单沿 M3.1 paired_keys 协议（46 键→P4 为 5 探针键）。
"""
from __future__ import annotations

import json
from pathlib import Path

from retail_lab.trace_v2 import _history_sha


def input_sha256(messages: list) -> str:
    """§1.4：干预锚点/格输入 = 消息前缀 canonical sha（_history_sha 同源）。"""
    return _history_sha(
        [{"role": getattr(m, "role", None), "content": getattr(m, "content", None)}
         for m in messages], len(messages))


def model_config_sha(config: dict) -> str:
    """canonical JSON sha（键排序/紧凑分隔/ensure_ascii=False，不含密钥）。"""
    from retail_lab.trace import sha256_canonical  # noqa: PLC0415

    return sha256_canonical(config)


def freeze_paired_keys(rows: list[dict], out_path: Path, run_id: str) -> Path:
    """冻结清单（schema 沿 m31-paired-keys-v1）。"""
    out = {
        "schema": "m4-paired-keys-b4-v1", "run_id": run_id, "n": len(rows),
        "input_sha256_recipe": ("_history_sha 消息前缀 canonical sha"
                                "（M4_ARCH_PLAN §1.4，非 build_task_text）"),
        "model_config_sha_recipe": "canonical JSON sha（不含密钥）",
        "keys": [{"task_id": r["task_id"], "trial": r.get("trial", 0),
                  "input_sha256": r["input_sha256"],
                  "model_config_sha": r["model_config_sha"]} for r in rows],
    }
    Path(out_path).write_text(json.dumps(out, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    return Path(out_path)


def compare_paired_keys(expected: list[dict], actual: list[dict]) -> list[str]:
    """逐格比对：任一不匹配即列出（candidate 起跑前中止的判据）。"""
    mism = []
    for e, a in zip(expected, actual):
        if (e["input_sha256"] != a["input_sha256"]
                or e["model_config_sha"] != a["model_config_sha"]):
            mism.append({"task_id": e["task_id"], "kind": "key_mismatch"})
    if len(expected) != len(actual):
        mism.append({"kind": "count", "expected": len(expected),
                     "actual": len(actual)})
    return mism
