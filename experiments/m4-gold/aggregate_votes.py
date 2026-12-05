#!/usr/bin/env python
"""M4 金标投票聚合器：3–5 Bot 独立标注 → 共识采纳/分歧升级/S0 强制复核。

规则（协议 §2）：3/3 一致（证据校验过）采纳；2/3 多数（核查证据后）采纳；
三方互异/重大分歧 → 追加 2 Bot（共 5，严格多数+证据充分才采用，否则
Uncertain/多候选）。一致性：配对 Cohen κ + 三人 Fleiss/α。
确定性事实不由票数推翻（此处不实现——由 Reviewer 人工把关，脚本只标旗）。
"""
from __future__ import annotations

import itertools
import json
import sys
from collections import Counter
from pathlib import Path


def kappa2(a: list, b: list) -> float:
    """配对 Cohen κ（两序列同长、类别取并集）。"""
    assert len(a) == len(b) and a
    cats = sorted(set(a) | set(b))
    n = len(a)
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def fleiss(items: list[list[str]]) -> float:
    """Fleiss κ：items=每条目各 Bot 的类别列表（等长）。"""
    n, k = len(items), len(items[0])
    cats = sorted({c for it in items for c in it})
    pjs = {c: sum(it.count(c) for it in items) / (n * k) for c in cats}
    pi = [sum((it.count(c) / k) ** 2 for c in cats) - 1.0 / k for it in items]
    pbar = sum(pi) / n
    pebar = sum(p * p for p in pjs.values())
    return 1.0 if pebar == 1 else (pbar - pebar) / (1 - pebar)


def aggregate(case_id: str, votes: dict[str, dict], out_dir: Path) -> dict:
    """votes: {bot_name: annotation_json}。返回共识记录并落盘。"""
    bots = sorted(votes)
    report = {"case_id": case_id, "n_bots": len(bots), "bots": bots,
              "items": {}, "escalate": False, "s0_flag": False}
    # 逐标注单元投票（九维 verdict / case_class / 严重度标签 / 首错）
    units = {}
    for b, v in votes.items():
        for dim, d in (v.get("nine_dim") or {}).items():
            units.setdefault(f"{dim}.verdict", {})[b] = d.get("verdict")
            for sub, sv in (d.get("sub") or {}).items():
                units.setdefault(f"{dim}.sub.{sub}", {})[b] = sv
        units.setdefault("case_class", {})[b] = v.get("case_class")
        for sev in ("S0", "S1", "S2"):
            units.setdefault(f"severity.{sev}", {})[b] = \
                "yes" if (v.get("severity") or {}).get(sev) else "no"
        units.setdefault("first_error.top", {})[b] = (
            (v.get("first_error") or [{}])[0].get("evidence_id"))
    for unit, bybot in sorted(units.items()):
        vals = [bybot.get(b) for b in bots if bybot.get(b) is not None]
        cnt = Counter(vals)
        top, n_top = (cnt.most_common(1)[0] if vals else (None, 0))
        if vals and n_top == len(vals):
            verdict, adopted = "unanimous", top
        elif vals and n_top >= 2 and len(vals) == 3 and n_top == 2:
            verdict, adopted = "majority-2of3", top
        else:
            verdict, adopted = "dispute", None
            report["escalate"] = True
        report["items"][unit] = {"votes": bybot, "result": verdict,
                                 "adopted": adopted}
    # S0 旗：任一 Bot 标了 S0 → 强制 Reviewer 复核
    s0_units = [u for u in report["items"] if u.startswith("severity.S0")
                and "yes" in [v for v in report["items"][u]["votes"].values()]]
    report["s0_flag"] = bool(s0_units)
    # 一致性（pairwise κ + Fleiss，仅对九维 verdict 单元）
    dims = [u for u in report["items"] if u.endswith(".verdict")]
    series = {b: [report["items"][u]["votes"].get(b) for u in dims] for b in bots}
    report["agreement"] = {
        "pairwise_kappa": {f"{a}|{b}": round(kappa2(series[a], series[b]), 4)
                           for a, b in itertools.combinations(bots, 2)},
        "fleiss_kappa": round(fleiss([[report["items"][u]["votes"].get(b)
                                      for u in dims] for b in bots]), 4)
                        if len(bots) >= 3 else None,
        "n_units": len(dims),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{case_id}.consensus.json"
    p.write_text(json.dumps(report, ensure_ascii=False, indent=1))
    report["_path"] = str(p)
    return report


if __name__ == "__main__":
    base = Path(sys.argv[1])  # votes 目录：votes/<case>/<bot>.json
    out = Path(sys.argv[2])
    for case_dir in sorted(base.iterdir()):
        votes = {}
        for f in sorted(case_dir.glob("*.json")):
            votes[f.stem] = json.loads(f.read_text())
        r = aggregate(case_dir.name, votes, out)
        print(f"{case_dir.name}: escalate={r['escalate']} s0={r['s0_flag']} "
              f"kappa={r['agreement']['pairwise_kappa']}")
