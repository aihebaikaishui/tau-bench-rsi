"""M1-6 验收④：对 8787 网关做一次结构化输出探针（会产生少量费用）。

用法（需用户/Chief 批准的预算）：
    KARE_GATEWAY_KEY=... .venv/bin/python scripts/probe_structured_output.py \
        --out experiments/m1-model-probe/structured_output.json

只认 `KARE_GATEWAY_KEY`（fail-closed，不回退其它变量）；密钥不落盘、不打印。
返回码：0=请求成功且 JSON 通过 schema 校验；2=校验失败；1=配置/请求错误。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from retail_lab.gateway_probe import run_structured_probe  # noqa: E402

GATEWAY_KEY_ENV = "KARE_GATEWAY_KEY"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="M1-6 结构化输出探针")
    parser.add_argument("--model", default="openai/global.moonshotai.kimi-k3")
    parser.add_argument("--api-base", default="http://127.0.0.1:8787")
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    key = (os.environ.get(GATEWAY_KEY_ENV) or "").strip()
    if not key:
        print(f"{GATEWAY_KEY_ENV} 未设置；拒绝发请求", file=sys.stderr)
        return 1
    if key.startswith("[secret:"):
        print(f"{GATEWAY_KEY_ENV} 是未展开的占位符；拒绝发请求", file=sys.stderr)
        return 1
    os.environ["OPENAI_API_KEY"] = key

    base = args.api_base.rstrip("/")
    if not base.endswith("/v1"):
        base += "/v1"

    result = run_structured_probe(
        args.model, api_base=base, max_tokens=args.max_tokens
    )
    result["ran_at"] = datetime.now(timezone.utc).isoformat()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    parsed = result["parsed"]
    headers = result["response_headers"] or {}
    print(
        f"valid={parsed['valid']} errors={parsed['errors']} "
        f"wire_sha256={headers.get('x-kare-wire-sha256')} "
        f"usage={result['usage']} out={args.out}"
    )
    return 0 if parsed["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
