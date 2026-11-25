#!/usr/bin/env python3
"""M1-7：把一条已冻结的 v1 trace 只读导出为 v2 sidecar（不碰 trace/frozen）。

示例：
  .venv/bin/python scripts/export_trace_v2.py \
    --trace experiments/m1-smoke-a4/trace.jsonl \
    --frozen experiments/m1-smoke-a4/frozen.json \
    --out experiments/m1-smoke-a4/trace_v2.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from retail_lab.trace import (  # noqa: E402
    TRACE_V2_SCHEMA_VERSION,
    load_trace,
    validate_records,
    validate_trace,
)
from retail_lab.trace_v2 import export_from_v1  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="v1 trace → v2 sidecar（只读转换）")
    parser.add_argument("--trace", required=True, type=Path)
    parser.add_argument("--frozen", type=Path, default=None)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)

    out = args.out.resolve()
    for protected in (args.trace, args.frozen):
        if protected is not None and protected.resolve() == out:
            parser.error("--out 不能覆盖 trace / frozen")
    if out.exists():
        parser.error(f"--out 已存在，拒绝覆盖：{out}")

    v1 = load_trace(args.trace)
    v1_summary = validate_trace(args.trace, args.frozen)
    frozen = (
        json.loads(args.frozen.read_text(encoding="utf-8"))
        if args.frozen is not None
        else None
    )
    v2 = export_from_v1(v1, frozen)
    v2_summary = validate_records(v2)

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as handle:
        from retail_lab.trace import canonical_json

        for record in v2:
            handle.write(canonical_json(record) + "\n")

    kinds: dict[str, int] = {}
    for record in v2:
        kinds[record["record_kind"]] = kinds.get(record["record_kind"], 0) + 1
    print(
        json.dumps(
            {
                "out": str(out),
                "source_trace_sha256": v1_summary["trace_sha256"],
                "v2_schema_version": TRACE_V2_SCHEMA_VERSION,
                "v2_n_records": v2_summary["n_records"],
                "v2_trace_sha256": v2_summary["trace_sha256"],
                "record_kinds": kinds,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
