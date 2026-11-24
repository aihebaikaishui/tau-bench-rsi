#!/usr/bin/env python3
"""Build the frozen Retail data splits (M0-6).

User decision (Q4, 2026-11-24): Test = retail_50 (n=50, FROZEN).
Remaining 64 tasks -> Dev 30 / Regression 16 / Holdout 18; Smoke = 5 tasks
taken from Dev and always passed explicitly via --task-ids.

Frames:
  retail50    ACTIVE / FROZEN
              Test 50 + Dev 30 (Smoke ⊂ Dev) + Regression 16 + Holdout 18 = 114
  official40  BACKUP-ALTERNATIVE (kept for reference, not used in experiments)
              Test 40 + Smoke 5 + Dev 30 + Regression 39 = 114

Rules:
- Test is copied verbatim from its source and frozen.
- Pool (114 - Test) is stratified by gold write-action family; Dev, then
  Regression, then Holdout are allocated by largest-remainder, deterministic
  by sha256("retail-split-v1:"+id).
- Holdout: optional, never used for development/tuning/optimization, only for
  the final report if enabled.
- This script reads task IDs and gold action *names* only; never gold
  arguments or expected communicate text.

Usage:
    python3 data/splits/build_splits.py --frame retail50 \
        --tasks <path>/retail/tasks.json --split <path>/retail/split_tasks.json \
        --subset <path>/task_subsets/retail_50.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, OrderedDict
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_VERSION = "2.0.0"
SEED_TAG = "retail-split-v1"

FRAMES = {
    "retail50": {
        "status": "FROZEN",
        "dev": 30,
        "regression": 16,
        "holdout": 18,
        "smoke_from_dev": True,
        "smoke": 5,
    },
    "official40": {
        "status": "BACKUP-ALTERNATIVE",
        "dev": 30,
        "regression": 39,
        "holdout": 0,
        "smoke_from_dev": False,
        "smoke": 5,
    },
}

WRITE_ACTIONS = {
    "return_delivered_order_items",
    "exchange_delivered_order_items",
    "cancel_pending_order",
    "modify_pending_order_items",
    "modify_pending_order_address",
    "modify_pending_order_payment",
    "modify_user_address",
}
ADDRESS_ACTIONS = {"modify_pending_order_address", "modify_user_address"}

DECISIONS = {
    "retail50": {
        "status": "FROZEN",
        "decided_at": "2026-11-24",
        "decision": "Q4",
        "approver": "user",
        "basis": "用户 2026-11-24 批准：Test = retail_50（n=50），作为唯一正式 Test 口径",
        "freeze_basis": "sha256 of each written <set>.json, recorded in sets[*].sha256",
        "change_policy": "ID lists may only change via docs/PLAN_CHANGES.md, then rebuild; never use Test for tuning",
        "verify": "python3 data/splits/verify_splits.py --tasks <tasks.json> --split <split_tasks.json> --subset <retail_50.json>",
    },
    "official40": {
        "status": "BACKUP-ALTERNATIVE",
        "decided_at": "2026-11-24",
        "decision": "Q4",
        "approver": "user",
        "basis": "Q4 未选该口径：仅作备选/复核参考，不用于正式实验，不得删除",
        "change_policy": "kept read-only as alternative caliber",
    },
}

SMOKE_CATEGORIES = [    "exchange_only",
    "return_only",
    "modify_items_only",
    "cancel_only",
    "no_write",
]


def sort_key(task_id: str) -> str:
    return hashlib.sha256(f"{SEED_TAG}:{task_id}".encode()).hexdigest()


def stratum(task: dict) -> str:
    """Coarse behavioural family, from gold action *names* only."""
    names = [a["name"] for a in (task["evaluation_criteria"].get("actions") or [])]
    writes = sorted({n for n in names if n in WRITE_ACTIONS})
    if not writes:
        return "no_write"
    if len(writes) > 1:
        return "multi"
    (only,) = writes
    return {
        "exchange_delivered_order_items": "exchange_only",
        "return_delivered_order_items": "return_only",
        "cancel_pending_order": "cancel_only",
        "modify_pending_order_items": "modify_items_only",
        "modify_pending_order_address": "address_only",
        "modify_pending_order_payment": "payment_only",
    }.get(only, "multi")


def largest_remainder(sizes: dict[str, int], target: int) -> dict[str, int]:
    total = sum(sizes.values())
    if total == 0:
        return {k: 0 for k in sizes}
    if target > total:
        raise ValueError(f"target {target} exceeds pool {total}")
    quotas = {k: v * target / total for k, v in sizes.items()}
    alloc = {k: int(q) for k, q in quotas.items()}
    rest = target - sum(alloc.values())
    order = sorted(sizes, key=lambda k: (-(quotas[k] - alloc[k]), k))
    for k in order[:rest]:
        alloc[k] += 1
    return alloc


def allocate(pool: list[str], strata: dict[str, str], sizes: dict[str, int]) -> dict[str, list[str]]:
    """Stratified deterministic allocation of the pool into named sets."""
    by_cat: dict[str, list[str]] = OrderedDict()
    for tid in sorted(pool, key=sort_key):
        by_cat.setdefault(strata[tid], []).append(tid)
    remaining = {k: list(v) for k, v in by_cat.items()}
    out = {name: [] for name in sizes}
    for name, n in sizes.items():
        alloc = largest_remainder({k: len(v) for k, v in remaining.items()}, n)
        for cat, k in alloc.items():
            out[name].extend(remaining[cat][:k])
            remaining[cat] = remaining[cat][k:]
        out[name] = sorted(out[name], key=int)
    leftover = sorted((t for v in remaining.values() for t in v), key=int)
    if leftover:
        raise ValueError(f"unallocated tasks: {leftover}")
    return out


def pick_smoke(dev: list[str], strata: dict[str, str], known_issue: set[str], n: int) -> list[str]:
    clean = [t for t in dev if t not in known_issue]
    smoke: list[str] = []
    for cat in SMOKE_CATEGORIES:
        cands = sorted((t for t in clean if strata[t] == cat), key=sort_key)
        if cands:
            smoke.append(cands[0])
    for tid in sorted((t for t in clean if t not in smoke), key=sort_key):
        if len(smoke) >= n:
            break
        smoke.append(tid)
    if len(smoke) != n:
        raise ValueError(f"smoke size {len(smoke)} != {n}")
    return sorted(smoke, key=int)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, obj: dict) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frame", required=True, choices=sorted(FRAMES))
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--split", required=True)
    ap.add_argument("--subset")
    ap.add_argument("--out", default="data/splits")
    args = ap.parse_args()

    cfg = FRAMES[args.frame]
    tasks_path, split_path = Path(args.tasks), Path(args.split)
    tasks = json.loads(tasks_path.read_bytes())
    official = json.loads(split_path.read_bytes())
    by_id = {str(t["id"]): t for t in tasks}
    all_ids = set(by_id)

    train_ids = [str(i) for i in official["train"]]
    official_test = [str(i) for i in official["test"]]
    if len(set(train_ids)) != len(train_ids) or len(set(official_test)) != len(official_test):
        raise SystemExit("duplicate ids in official split")
    if set(train_ids) & set(official_test) or set(train_ids) | set(official_test) != all_ids:
        raise SystemExit("official split does not tile tasks.json")

    source = {
        "tasks_json": str(tasks_path),
        "tasks_json_sha256": sha256(tasks_path),
        "tasks_json_n": len(tasks),
        "split_tasks_json": str(split_path),
        "split_tasks_json_sha256": sha256(split_path),
        "upstream_repo": "sierra-research/tau2-bench",
        "upstream_commit": "01e812d1d1c4df6d8d2299bf175e482527112244",
        "upstream_commit_note": "last commit touching retail/tasks.json on main, verified 2026-11-24",
    }

    if args.frame == "retail50":
        if not args.subset:
            raise SystemExit("--subset is required for --frame retail50")
        subset_path = Path(args.subset)
        subset = json.loads(subset_path.read_bytes())
        test_ids = sorted((str(i) for i in subset["task_ids"]), key=int)
        if subset.get("name") != "retail_50" or len(test_ids) != 50:
            raise SystemExit("subset is not retail_50 / n != 50")
        if not set(test_ids) <= all_ids:
            raise SystemExit("subset ids missing from tasks.json")
        pool = sorted(all_ids - set(test_ids), key=int)
        source["subset_json"] = str(subset_path)
        source["subset_json_sha256"] = sha256(subset_path)
        source["subset_declared"] = {k: subset.get(k) for k in ("name", "strategy", "stratifier", "seed", "created")}
        source["subset_frame"] = subset.get("frame")
        test_rule = (
            "task_subsets/retail_50.json verbatim; overlaps official train on "
            f"{len(set(test_ids) & set(train_ids))} tasks and official test on "
            f"{len(set(test_ids) & set(official_test))} tasks"
        )
    else:
        test_ids = sorted(official_test, key=int)
        pool = sorted(all_ids - set(test_ids), key=int)
        test_rule = "official split_tasks.json test, train/test strictly disjoint"

    known_issue = {tid: t.get("issues", []) for tid, t in by_id.items() if t.get("issues")}
    strata = {tid: stratum(by_id[tid]) for tid in all_ids}

    sizes = {
        name: cfg[name]
        for name in ("dev", "regression", "holdout")
        if cfg[name] > 0
    }

    if cfg["smoke_from_dev"]:
        if sum(sizes.values()) != len(pool):
            raise SystemExit(f"configured sizes {sizes} != pool {len(pool)}")
        parts = allocate(pool, strata, sizes)
        smoke = pick_smoke(parts["dev"], strata, set(known_issue), cfg["smoke"])
        if not set(smoke) <= set(parts["dev"]):
            raise SystemExit("smoke task not in dev")
    else:
        # Smoke is a separate set carved out of the pool first.
        smoke = pick_smoke(pool, strata, set(known_issue), cfg["smoke"])
        rest = [t for t in pool if t not in set(smoke)]
        if sum(sizes.values()) != len(rest):
            raise SystemExit(f"configured sizes {sizes} != remaining pool {len(rest)}")
        parts = allocate(rest, strata, sizes)

    sets: dict[str, list[str]] = {**parts, "smoke": smoke, "test": test_ids}

    out = Path(args.out) / args.frame
    out.mkdir(parents=True, exist_ok=True)

    for name, ids in sets.items():
        payload = {
            "set": name,
            "role": {
                "smoke": "pipeline smoke test + single-task cost calibration (explicit --task-ids only)",
                "dev": "failure analysis and optimization",
                "regression": "regression gate for candidate versions",
                "holdout": "optional final check; never used for development, tuning or optimization",
                "test": "held-out final evaluation, FROZEN; never used for optimization",
            }[name],
            "n": len(ids),
            "task_ids": ids,
            "strata": {tid: strata[tid] for tid in ids},
            "known_issue_tasks": [tid for tid in ids if tid in known_issue],
        }
        if name in ("dev", "regression", "holdout", "test", "smoke"):
            payload["status"] = "FROZEN" if args.frame == "retail50" else cfg["status"]
        if name == "dev" and cfg["smoke_from_dev"]:
            payload["smoke_subset"] = smoke
            payload["note"] = "includes the 5 Smoke tasks; those are excluded from analysis denominators only if declared"
        write_json(out / f"{name}.json", payload)

    tile = set(sets["test"]) | set(sets["dev"]) | set(sets["regression"])
    if cfg["holdout"] > 0:
        tile |= set(sets["holdout"])
    if not cfg["smoke_from_dev"]:
        tile |= set(sets["smoke"])
    if tile != all_ids:
        raise SystemExit("sets do not tile the task space")
    if cfg["smoke_from_dev"] and not set(sets["smoke"]) <= set(sets["dev"]):
        raise SystemExit("smoke is not a subset of dev")
    if set(sets["test"]) & (set(sets["dev"]) | set(sets["regression"]) | set(sets.get("holdout", []))):
        raise SystemExit("test overlaps dev/regression/holdout")

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "domain": "retail",
        "frame": args.frame,
        "status": cfg["status"],
        "status_note": (
            "Q4 decided: Test = retail_50 (n=50). Frozen 2026-11-24; any change requires docs/PLAN_CHANGES.md."
            if args.frame == "retail50"
            else "Kept as alternative caliber only; not used in experiments. Do not delete."
        ),
        "frozen": args.frame == "retail50",
        "decision": DECISIONS[args.frame] if args.frame in DECISIONS else None,
        "generator": {
            "script": "data/splits/build_splits.py",
            "script_version": SCRIPT_VERSION,
            "script_sha256": sha256(Path(__file__)),
        },
        "source": source,
        "official_split": {k: len(v) for k, v in official.items()},
        "rules": {
            "seed_tag": SEED_TAG,
            "test": test_rule,
            "pool": "all 114 tasks minus Test",
            "dev": f"stratified allocation of {cfg['dev']} tasks from the pool",
            "regression": f"{cfg['regression']} tasks after dev",
            "holdout": f"{cfg['holdout']} tasks after regression; never used for dev/tuning",
            "smoke": "one task per category (exchange/return/modify_items/cancel/no_write), min sha256, clean tasks only",
            "smoke_from_dev": cfg["smoke_from_dev"],
        },
        "sets": {
            name: {
                "n": len(ids),
                "sha256": sha256(out / f"{name}.json"),
                "strata": dict(Counter(strata[t] for t in ids)),
                "known_issue_tasks": [t for t in ids if t in known_issue],
            }
            for name, ids in sets.items()
        },
        "tile_check": {"union_n": len(tile), "all_114": tile == all_ids, "smoke_subset_of_dev": set(sets["smoke"]) <= set(sets["dev"])},
        "known_issue_tasks": known_issue,
    }
    write_json(out / "manifest.json", manifest)

    print(json.dumps({
        "frame": args.frame,
        "status": cfg["status"],
        "test_n": len(sets["test"]),
        "dev_n": len(sets["dev"]),
        "regression_n": len(sets["regression"]),
        "holdout_n": len(sets.get("holdout", [])),
        "smoke": sets["smoke"],
        "tile": manifest["tile_check"],
        "sets": {k: v["sha256"] for k, v in manifest["sets"].items()},
        "known_issue_tasks": {t: sorted({i["id"] for i in issues}) for t, issues in known_issue.items()},
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
