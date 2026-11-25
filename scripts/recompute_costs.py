#!/usr/bin/env python3
"""按 `frozen.json` 内嵌价目重算一次 run 的成本（零成本、不调模型）。

用途：Reviewer/M1-6 缓存分账修正后，把旧 trace 的 `cost_usd` 按新公式重算，
给出「旧记账 / 新记账 / 差额」，不修改 trace 文件本身。
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))


def _load_run_trace():
    path = REPO_ROOT / "scripts" / "run_trace.py"
    spec = importlib.util.spec_from_file_location("run_trace_for_recompute", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exp-id", required=True, help="experiments/<exp-id>/")
    parser.add_argument("--out", help="可选：把重算汇总写成 JSON")
    parser.add_argument(
        "--pricing-file",
        type=Path,
        help="与 frozen pricing.file_sha256 匹配的价目快照；默认 configs/pricing.yaml",
    )
    args = parser.parse_args()

    rt = _load_run_trace()
    exp_dir = REPO_ROOT / "experiments" / args.exp_id
    frozen_path = exp_dir / "frozen.json"
    trace_path = exp_dir / "trace.jsonl"
    frozen = json.loads(frozen_path.read_text(encoding="utf-8"))
    snap = frozen["frozen"]
    trace_pricing = snap["pricing"]
    # frozen 只存价目版本/文件哈希，不存整表；必须用与 file_sha256 一致的那份价目，
    # 否则重算结果无法声称与当时口径一致（Reviewer MINOR-1）。
    pricing_path = args.pricing_file or rt.PRICING_PATH
    current_sha = hashlib.sha256(pricing_path.read_bytes()).hexdigest()
    frozen_sha = trace_pricing.get("file_sha256")
    if frozen_sha and current_sha != frozen_sha:
        raise SystemExit(
            "价目文件与 frozen 不一致，拒绝重算：\n"
            f"  frozen version={trace_pricing.get('version')} sha256={frozen_sha}\n"
            f"  used     {pricing_path} sha256={current_sha}\n"
            "  请用 --pricing-file 指向与 frozen 一致的快照（例如 git show <commit>:configs/pricing.yaml）。"
        )
    pricing = rt.load_pricing(pricing_path)
    records = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines() if line]

    role_of = {"agent": "agent", "user_simulator": "user_simulator"}
    totals_new: dict[str, float] = {}
    totals_old: dict[str, float] = {}
    changed = 0
    for record in records:
        role = None
        new = None
        old = None
        if record.get("record_kind") == "message" and record.get("actor") in role_of:
            role = role_of[record["actor"]]
            usage = record.get("usage") or {}
            new = rt.message_cost(
                pricing,
                role,
                usage.get("input_tokens"),
                usage.get("output_tokens"),
                usage.get("cached_input_tokens"),
                usage.get("cache_write_input_tokens"),
            )
            old = record.get("cost_usd")
        elif record.get("record_kind") == "judge_call":
            role = "judge"
            new = rt.message_cost(
                pricing,
                role,
                record.get("input_tokens"),
                record.get("output_tokens"),
                record.get("cached_input_tokens"),
                record.get("cache_write_input_tokens"),
            )
            old = record.get("cost_usd")
        if role is None or old is None or new is None:
            continue
        totals_new[role] = totals_new.get(role, 0.0) + new
        totals_old[role] = totals_old.get(role, 0.0) + old
        if abs(new - old) > 1e-12:
            changed += 1

    summary = {
        "exp_id": args.exp_id,
        "trace_pricing_version": trace_pricing.get("version"),
        "trace_pricing_sha256": frozen_sha,
        "pricing_file_used": str(pricing_path),
        "pricing_sha256_match": (not frozen_sha) or current_sha == frozen_sha,
        "pricing_version_used": pricing.get("version"),
        "records_scanned": len(records),
        "records_changed": changed,
        "cost_by_role": {
            role: {"old_usd": round(totals_old.get(role, 0.0), 10), "new_usd": round(totals_new.get(role, 0.0), 10)}
            for role in sorted(set(totals_new) | set(totals_old))
        },
        "total": {
            "old_usd": round(sum(totals_old.values()), 10),
            "new_usd": round(sum(totals_new.values()), 10),
        },
    }
    summary["total"]["ratio"] = (
        round(summary["total"]["old_usd"] / summary["total"]["new_usd"], 4)
        if summary["total"]["new_usd"]
        else None
    )
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
