#!/usr/bin/env python
"""补齐 M1-2 frozen 的两个 null 哈希——**旁证文件，不重跑、不改 frozen/trace**。

`frozen.json` 在首次 judge 调用前就已写入，所以：
- `judges.nl_assertions.prompt_sha256` 为 null（`judge.py:judge_record()` 取第一次
  judge 调用的 system prompt 摘要，冻结时还没有调用）；
- `finish.verdicts_sha256` 为 null（M1-2 没有 verdict 缓存文件，按 DESIGN §5.5.1
  的语义本来就该是 null）。

本脚本从**已有 trace** 零成本复算两份旁证，写 `experiments/<id>/judge_evidence.json`：
1. judge 模板 sha = system-only prompt 摘要。不重放、不调模型：把锁定上游
   `tau2/evaluator/evaluator_nl_assertions.py` 的 `generate` 换成捕获器，用真实
   trajectory/assertions 走一遍消息构造，取其中 system 段的摘要（与
   `judge.py:_prompt_digest(system_only=True)` 同一口径）。
2. 完整 prompt 对拍：对每次 judge_call 用 trace 里该 (task,trial) 的消息 + 该次
   的断言原文重建 prompt，摘要必须等于 trace 记录的 `prompt_sha256`；全量命中
   才算模板/轨迹重建可信。
3. verdicts 规范化 hash：`retail_lab.trace.verdicts_sha256()`（ADR-0014）。

用法：
    .venv/bin/python scripts/derive_judge_evidence.py experiments/m1-A-001
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "upstream" / "tau2-bench" / "src"))

from retail_lab.judge import _prompt_digest  # noqa: E402
from retail_lab.trace import (  # noqa: E402
    compute_frozen_sha256,
    compute_trace_sha256,
    sha256_text,
    verdicts_sha256,
)

UPSTREAM_EVALUATOR = REPO_ROOT / "upstream/tau2-bench/src/tau2/evaluator/evaluator_nl_assertions.py"
JUDGE_MODULE = REPO_ROOT / "src/retail_lab/judge.py"
SCHEMA = "m1-2/judge-evidence-v1"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_trace(path: Path) -> list[dict]:
    records = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def _capture_judge_messages(trajectory: list, assertions: list) -> list:
    """用锁定上游 evaluator 的构造逻辑产出 judge messages，不联网、不发请求。"""
    import tau2.evaluator.evaluator_nl_assertions as evaluator

    captured: dict = {}
    original = evaluator.generate

    def fake_generate(**kwargs):
        captured.update(kwargs)
        raise RuntimeError("capture-only")

    evaluator.generate = fake_generate
    try:
        evaluator.NLAssertionsEvaluator.evaluate_nl_assertions(
            trajectory=trajectory, nl_assertions=assertions
        )
    except RuntimeError:
        pass
    finally:
        evaluator.generate = original
    return captured["messages"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exp_dir", type=Path, help="experiments/<id> 目录")
    parser.add_argument("--out", type=Path, default=None, help="输出路径（默认 <exp_dir>/judge_evidence.json）")
    args = parser.parse_args()

    exp_dir = args.exp_dir.resolve()
    frozen_doc = json.loads((exp_dir / "frozen.json").read_text(encoding="utf-8"))
    frozen = frozen_doc["frozen"]
    finish = frozen_doc.get("finish") or {}
    frozen_sha = frozen_doc.get("frozen_sha256")
    records = load_trace(exp_dir / "trace.jsonl")

    # ---- 输入完整性：先证明读的是被验收的那份 ----
    trace_sha = compute_trace_sha256(records)
    recomputed_frozen_sha = compute_frozen_sha256(frozen)
    if recomputed_frozen_sha != frozen_sha:
        print(f"FAIL frozen_sha256 不符：{recomputed_frozen_sha} != {frozen_sha}", file=sys.stderr)
        return 1
    if finish.get("trace_sha256") != trace_sha:
        print(f"FAIL trace_sha256 不符：{trace_sha} != {finish.get('trace_sha256')}", file=sys.stderr)
        return 1

    meta = next(r for r in records if r["record_kind"] == "run_meta")
    judge_calls = [r for r in records if r["record_kind"] == "judge_call"]
    assertion_evals = [r for r in records if r["record_kind"] == "assertion_eval"]

    messages_by_key: dict[tuple, list] = defaultdict(list)
    for record in records:
        if record["record_kind"] == "message":
            messages_by_key[(str(record["task_id"]), record.get("trial"))].append(record)
    for key in messages_by_key:
        messages_by_key[key].sort(key=lambda r: r.get("turn_idx", -1))

    assertions_by_key: dict[tuple, list] = defaultdict(list)
    for record in assertion_evals:
        key = (str(record["task_id"]), record.get("trial"))
        assertions_by_key[key].append(record)
    for key in assertions_by_key:
        assertions_by_key[key].sort(key=lambda r: r["assertion_index"])

    # ---- 1) system prompt 摘要（= frozen.judges.nl_assertions.prompt_sha256 应有的值）----
    dummy_trajectory = [SimpleNamespace(role="assistant", content="x"), SimpleNamespace(role="user", content="y")]
    sys_messages = _capture_judge_messages(dummy_trajectory, ["dummy assertion"])
    system_prompt_sha = _prompt_digest(sys_messages, system_only=True)

    # ---- 2) 逐次 judge_call 完整 prompt 对拍（证明模板与轨迹重建可信）----
    matched = 0
    mismatches = []
    for call in judge_calls:
        key = (str(call["task_id"]), call.get("trial"))
        if key not in assertions_by_key:
            mismatches.append({"task_id": key[0], "trial": key[1], "reason": "缺少 assertion_eval 原文"})
            continue
        assertions = [r["assertion_text"] for r in assertions_by_key[key]]
        trajectory = [
            SimpleNamespace(role=m["role"], content=m.get("content"))
            for m in messages_by_key.get(key, [])
        ]
        messages = _capture_judge_messages(trajectory, assertions)
        digest = _prompt_digest(messages)
        if digest == call.get("prompt_sha256"):
            matched += 1
        else:
            mismatches.append(
                {"task_id": key[0], "trial": key[1], "recorded": call.get("prompt_sha256"), "reconstructed": digest}
            )

    # ---- 3) 判定内容索引 hash（ADR-0014）----
    canonical_verdicts_sha = verdicts_sha256(records)
    met_counts = Counter(r.get("met") for r in assertion_evals)
    template_matched = system_prompt_sha is not None and matched == len(judge_calls)

    evidence = {
        "schema_version": SCHEMA,
        "exp_id": frozen.get("exp_id") or exp_dir.name,
        "derived_at": _now(),
        "derived_by": "scripts/derive_judge_evidence.py",
        "status": "PASS" if template_matched else "FAIL",
        "source": {
            "trace_path": str((exp_dir / "trace.jsonl").relative_to(REPO_ROOT)),
            "trace_sha256": trace_sha,
            "frozen_path": str((exp_dir / "frozen.json").relative_to(REPO_ROOT)),
            "frozen_sha256": frozen_sha,
            "run_id": meta.get("run_id"),
            "upstream_commit": meta.get("upstream_commit"),
            "project_commit": (frozen.get("code") or {}).get("project_commit"),
        },
        "why_frozen_has_nulls": {
            "judges.nl_assertions.prompt_sha256": None,
            "finish.verdicts_sha256": None,
            "note": (
                "frozen 在首次 judge 调用前写入：prompt_sha256 由 judge_record() 取第一次调用的 "
                "system prompt 摘要，冻结时尚无调用；verdicts_sha256 只有「复用已有 verdict 缓存」"
                "（DESIGN §5.5.1）才有缓存文件身份，M1-2 无缓存，null 是正确值。本文件为旁证，"
                "不改 frozen.json / trace.jsonl。"
            ),
        },
        "judge": {
            "provider": (frozen["judges"]["nl_assertions"] or {}).get("provider"),
            "model": (frozen["judges"]["nl_assertions"] or {}).get("model"),
            "revision": (frozen["judges"]["nl_assertions"] or {}).get("revision"),
            "args": (frozen["judges"]["nl_assertions"] or {}).get("args"),
            "n_calls": len(judge_calls),
        },
        "judge_template": {
            "prompt_sha256_expected_value": system_prompt_sha,
            "scope": "只含 system 段（与 retail_lab.judge._prompt_digest(system_only=True) 同口径）",
            "source": str(UPSTREAM_EVALUATOR.relative_to(REPO_ROOT)),
            "source_file_sha256": _file_sha256(UPSTREAM_EVALUATOR),
            "judge_module_sha256": _file_sha256(JUDGE_MODULE),
            "method": "零成本：捕获锁定上游 evaluator 构造出的 messages，不联网、不调模型",
        },
        "prompt_reconstruction": {
            "n_calls": len(judge_calls),
            "n_matched": matched,
            "n_mismatched": len(mismatches),
            "mismatches": mismatches,
            "method": (
                "用 trace 中该 (task,trial) 的 message 记录按 turn_idx 重放轨迹、用该次 "
                "assertion_eval 的断言原文，经上游 evaluate_nl_assertions 重建 messages；"
                "摘要须等于 trace 记录的 judge_call.prompt_sha256"
            ),
        },
        "verdicts": {
            "n_assertion_evals": len(assertion_evals),
            "met": {str(k): v for k, v in sorted(met_counts.items(), key=lambda kv: str(kv[0]))},
            "canonical_sha256": canonical_verdicts_sha,
            "algorithm": (
                "ADR-0014：每条 assertion_eval 取 task_id/trial/assertion_index/"
                "assertion_text_sha256/met/verdict_source/prompt_sha256/judge{provider,model,revision}，"
                "按 (task_id 数值, trial, assertion_index) 排序，每行 canonical JSON，"
                "\\n 连接后末尾补 \\n，再 sha256"
            ),
            "note": "这是判定内容索引，不是 verdict 缓存文件身份；M1-3 缓存复算对比用此值",
        },
        "checks": {
            "frozen_sha256_recomputed_ok": True,
            "trace_sha256_recomputed_ok": True,
            "prompt_reconstruction_all_matched": matched == len(judge_calls),
        },
    }

    out = args.out or (exp_dir / "judge_evidence.json")
    out.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"[judge_evidence] written {out}")
    print(f"[judge_evidence] judge_template.prompt_sha256 = {system_prompt_sha}")
    print(f"[judge_evidence] prompt 重建对拍 {matched}/{len(judge_calls)} 命中")
    print(f"[judge_evidence] verdicts.canonical_sha256 = {canonical_verdicts_sha} (n={len(assertion_evals)}, met={dict(met_counts)})")
    return 0 if template_matched else 1


if __name__ == "__main__":
    raise SystemExit(main())
