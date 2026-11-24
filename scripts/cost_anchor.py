#!/usr/bin/env python
"""从上游 shipped results 反推单任务 token，按冻结价目表估算 GLM-5 成本。

只读上游 `data/tau2/results/final/*.json`，不发任何模型请求。

方法（口径见 docs/DESIGN.md §5.12.1）：
- 上游结果没有 usage 字段，但每条 assistant/user 消息带 `cost`（gpt-4.1 价：
  in $2e-6/token、out $8e-6/token）。
- out tokens ≈ (content + tool_call arguments 字符数) / 4；
  in tokens = (cost - out × 8e-6) / 2e-6。
- 再按 configs/pricing.yaml 的 GLM-5 价（in $1e-6、out $3.2e-6）重算单任务成本。

用法：
    UV_CACHE_DIR=upstream/tau2-bench/.uv-cache \
      uv run --no-sync python scripts/cost_anchor.py \
      upstream/tau2-bench/data/tau2/results/final/gpt-4.1-2025-04-14_retail_default_gpt-4.1-2025-04-14_4trials.json
"""

from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

GPT_IN, GPT_OUT = 2e-6, 8e-6
GLM_IN, GLM_OUT = 1.0e-6, 3.2e-6


def pct(xs: list[float], q: float) -> float:
    """线性插值分位数（与 V2 §8.1 口径一致）。"""
    xs = sorted(xs)
    k = (len(xs) - 1) * q
    f = int(k)
    c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)


def _text(m: dict) -> str:
    content = m.get("content") or ""
    if not isinstance(content, str):
        content = json.dumps(content, ensure_ascii=False)
    extra = "".join(
        json.dumps(tc.get("arguments") or {}, ensure_ascii=False)
        for tc in (m.get("tool_calls") or [])
    )
    return content + extra


def main(paths: list[str]) -> int:
    sims: list[dict] = []
    for p in paths:
        data = json.loads(Path(p).read_text())
        sims.extend(data["simulations"] if isinstance(data, dict) else data)
    if not sims:
        print("没有 simulation", file=sys.stderr)
        return 2

    per_task: list[float] = []
    role_in: dict[str, list[float]] = {}
    role_out: dict[str, list[float]] = {}
    nmsg, nassist = [], []
    for s in sims:
        msgs = s.get("messages") or []
        nmsg.append(len(msgs))
        nassist.append(sum(1 for m in msgs if m.get("role") == "assistant"))
        tin = tout = 0.0
        for m in msgs:
            role = m.get("role")
            cost = m.get("cost")
            if role not in ("assistant", "user") or cost is None:
                continue
            out = len(_text(m)) / 4.0
            inp = max(0.0, (cost - out * GPT_OUT) / GPT_IN)
            role_in.setdefault(role, []).append(inp)
            role_out.setdefault(role, []).append(out)
            tin += inp
            tout += out
        per_task.append(tin * GLM_IN + tout * GLM_OUT)

    print(f"simulations n={len(sims)}")
    for role in sorted(role_in):
        print(
            f"{role:9s} n={len(role_in[role]):5d} "
            f"in p50={pct(role_in[role], .5):7.0f} p90={pct(role_in[role], .9):7.0f} "
            f"| out p50={pct(role_out[role], .5):5.0f} p90={pct(role_out[role], .9):5.0f}"
        )
    print(
        f"messages p50={pct(nmsg, .5):.0f} p90={pct(nmsg, .9):.0f} max={max(nmsg)} "
        f"| assistant p50={pct(nassist, .5):.0f}"
    )
    print(
        "单任务 GLM-5（agent+user）USD: "
        f"p50={pct(per_task, .5):.4f} mean={st.mean(per_task):.4f} "
        f"p90={pct(per_task, .9):.4f} max={max(per_task):.4f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
