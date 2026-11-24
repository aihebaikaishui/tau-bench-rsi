#!/usr/bin/env python3
"""Verify the frozen Retail splits: tiling, disjointness, sizes, freeze hashes.

Layouts:
  retail50    test 50 + dev 30 (smoke ⊂ dev) + regression 16 + holdout 18 = 114
  official40  test 40 + smoke 5 + dev 30 + regression 39 = 114 (BACKUP-ALTERNATIVE)

Usage:
    python3 data/splits/verify_splits.py \
        --tasks <tasks.json> --split <split_tasks.json> --subset <retail_50.json>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

LAYOUTS = {
    "retail50": {
        "sets": ("test", "dev", "regression", "holdout"),
        "smoke_subset_of_dev": True,
        "expected": {"test": 50, "dev": 30, "regression": 16, "holdout": 18, "smoke": 5},
        "status": "FROZEN",
    },
    "official40": {
        "sets": ("test", "dev", "regression"),
        "smoke_subset_of_dev": False,
        "expected": {"test": 40, "dev": 30, "regression": 39, "smoke": 5},
        "status": "BACKUP-ALTERNATIVE",
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--split", required=True)
    ap.add_argument("--subset", required=True)
    ap.add_argument("--dir", default="data/splits")
    args = ap.parse_args()

    root = Path(args.dir)
    tasks_path, split_path, subset_path = Path(args.tasks), Path(args.split), Path(args.subset)
    all_ids = {str(t["id"]) for t in json.loads(tasks_path.read_bytes())}
    official = json.loads(split_path.read_bytes())
    official_test = {str(i) for i in official["test"]}
    retail50 = {str(i) for i in json.loads(subset_path.read_bytes())["task_ids"]}

    errors: list[str] = []
    for frame, layout in LAYOUTS.items():
        fdir = root / frame
        if not fdir.is_dir():
            errors.append(f"{frame}: directory missing")
            continue
        manifest = json.loads((fdir / "manifest.json").read_bytes())
        if manifest.get("status") != layout["status"]:
            errors.append(f"{frame}: manifest status {manifest.get('status')} != {layout['status']}")
        if frame == "retail50" and not manifest.get("frozen"):
            errors.append(f"{frame}: manifest not marked frozen")
        for key in ("tasks_json_sha256", "upstream_commit"):
            if not manifest.get("source", {}).get(key):
                errors.append(f"{frame}: manifest missing source.{key}")

        # (a) actual input bytes must match the hashes frozen in manifest.source.*
        src = manifest.get("source", {})
        input_hashes = [("tasks_json_sha256", tasks_path), ("split_tasks_json_sha256", split_path)]
        if frame == "retail50":
            input_hashes.append(("subset_json_sha256", subset_path))
        for key, path in input_hashes:
            want = src.get(key)
            got = sha256(path)
            if not want:
                errors.append(f"{frame}: manifest missing source.{key}")
            elif got != want:
                errors.append(f"{frame}: {path} sha256 {got} != manifest.source.{key} {want}")

        # (b) frozen frame must carry the user decision that authorized it
        if frame == "retail50":
            dec = manifest.get("decision") or {}
            if dec.get("approver") != "user":
                errors.append(f"{frame}: decision.approver {dec.get('approver')!r} != 'user'")
            if dec.get("decided_at") != "2026-11-24":
                errors.append(f"{frame}: decision.decided_at {dec.get('decided_at')!r} != '2026-11-24'")
        gen = manifest.get("generator", {})
        if not gen.get("script_version") or not gen.get("script_sha256"):
            errors.append(f"{frame}: manifest missing generator version/sha256")
        build_script = Path(__file__).with_name("build_splits.py")
        if gen.get("script_sha256") != sha256(build_script):
            errors.append(
                f"{frame}: generator sha256 {gen.get('script_sha256')} != actual {sha256(build_script)}"
            )
        expected_source = {
            "tasks_json_sha256": sha256(tasks_path),
            "split_tasks_json_sha256": sha256(split_path),
        }
        if frame == "retail50":
            expected_source["subset_json_sha256"] = sha256(subset_path)
        for key, digest in expected_source.items():
            if manifest.get("source", {}).get(key) != digest:
                errors.append(f"{frame}: source.{key} {manifest.get('source', {}).get(key)} != actual {digest}")

        sets: dict[str, set[str]] = {}
        for name, n in layout["expected"].items():
            p = fdir / f"{name}.json"
            if not p.is_file():
                errors.append(f"{frame}/{name}.json missing")
                continue
            d = json.loads(p.read_bytes())
            ids = [str(i) for i in d["task_ids"]]
            sets[name] = set(ids)
            if len(ids) != n or d.get("n") != n:
                errors.append(f"{frame}/{name}: n={len(ids)} expected {n}")
            if len(set(ids)) != len(ids):
                errors.append(f"{frame}/{name}: duplicate ids")
            if ids != sorted(ids, key=int):
                errors.append(f"{frame}/{name}: ids not numerically sorted")
            if not set(ids) <= all_ids:
                errors.append(f"{frame}/{name}: ids outside tasks.json")
            rec = manifest.get("sets", {}).get(name, {}).get("sha256")
            if rec != sha256(p):
                errors.append(f"{frame}/{name}: file sha256 != manifest ({rec} vs {sha256(p)})")
            if name != "smoke" and d.get("status") != layout["status"]:
                errors.append(f"{frame}/{name}: payload status {d.get('status')} != {layout['status']}")

        if len(sets) != len(layout["expected"]):
            continue
        main_sets = [s for s in layout["sets"]]
        overlap_pairs = 0
        for i in range(len(main_sets)):
            for j in range(i + 1, len(main_sets)):
                ov = sets[main_sets[i]] & sets[main_sets[j]]
                if ov:
                    overlap_pairs += 1
                    errors.append(f"{frame}: {main_sets[i]} ∩ {main_sets[j]} = {sorted(ov, key=int)}")
        if layout["smoke_subset_of_dev"]:
            if not sets["smoke"] <= sets["dev"]:
                errors.append(f"{frame}: smoke not a subset of dev")
        elif sets["smoke"] & set().union(*(sets[s] for s in layout["sets"])):
            errors.append(f"{frame}: smoke overlaps main sets")
        union = set().union(*(sets[s] for s in layout["sets"])) | (
            set() if layout["smoke_subset_of_dev"] else sets["smoke"]
        )
        if union != all_ids:
            errors.append(f"{frame}: sets do not tile the 114-task space")

        if frame == "retail50" and sets["test"] != retail50:
            errors.append(f"{frame}/test: differs from task_subsets/retail_50.json")
        if frame == "official40" and sets["test"] != official_test:
            errors.append(f"{frame}/test: differs from official split_tasks.json test")
        frame_test = sets["test"]
        for name in ("smoke", "dev", "regression", "holdout"):
            if name in sets and sets[name] & frame_test:
                errors.append(f"{frame}: {name} contains test tasks")

        print(
            f"{frame} [{manifest.get('status')}]: test={len(sets['test'])} dev={len(sets['dev'])} "
            f"regression={len(sets['regression'])}"
            + (f" holdout={len(sets['holdout'])}" if "holdout" in sets else "")
            + f" smoke={len(sets['smoke'])} union={len(union)} "
            + f"disjoint={'yes' if overlap_pairs == 0 else 'no'} ({overlap_pairs} overlapping pairs)"
            + (" smoke⊂dev=yes" if layout["smoke_subset_of_dev"] else "")
        )

    print("hashes:")
    print(f"  tasks.json     {sha256(tasks_path)}  ({len(all_ids)} tasks)")
    print(f"  split_tasks    {sha256(split_path)}")
    print(f"  retail_50      {sha256(subset_path)}")

    if errors:
        print("FAILED:")
        for e in errors:
            print("  -", e)
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
