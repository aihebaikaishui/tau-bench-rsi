#!/usr/bin/env python3
"""零成本重建结构化探针的请求体/schema 证据（不调模型）。

`experiments/m1-model-probe/structured_output.json` 是真实探针产物，但旧版
`run_structured_probe()` 没把请求体与 schema 落盘。本脚本按产物里的 model /
api_base 重建同一条请求，校验 `request_sha256` 与产物一致后再写证据文件。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab import gateway_probe as probe  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", required=True, help="真实探针产物 structured_output.json")
    parser.add_argument("--out", required=True, help="证据输出路径（$0）")
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--reasoning-effort", default="none")
    args = parser.parse_args()

    artifact = json.loads(Path(args.artifact).read_text(encoding="utf-8"))
    kwargs = probe.structured_request_kwargs(
        artifact["model"],
        artifact["api_base"],
        max_tokens=args.max_tokens,
        reasoning_effort=args.reasoning_effort,
    )
    rebuilt = probe.request_wire_sha256(kwargs)
    recorded = artifact.get("request_sha256")
    if rebuilt != recorded:
        print(
            f"request_sha256 不一致：重建 {rebuilt} != 产物 {recorded}；"
            "参数（max_tokens/effort/prompt）可能与当时不同，拒绝写证据",
            file=sys.stderr,
        )
        return 1
    evidence = {
        "schema_version": probe.SCHEMA_VERSION,
        "schema_name": probe.SCHEMA_NAME,
        "schema": probe.STRUCTURED_SCHEMA,
        "model": artifact["model"],
        "api_base": artifact["api_base"],
        "request": kwargs,
        "request_sha256": rebuilt,
        "source_artifact": str(Path(args.artifact)),
        "note": "由真实产物按同参数重建，sha256 对拍一致；$0，不调模型",
    }
    Path(args.out).write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"OK request_sha256={rebuilt} out={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
