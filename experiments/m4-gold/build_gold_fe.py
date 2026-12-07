#!/usr/bin/env python
"""M4-2 first_error 金标重建（E2 预注册 §3 协议，零付费、确定性）。

背景：aggregate_votes.py 已把 first_error.top 搬进 consensus（票源完好），
但 GOLD_*_LABELS.json 冻结时未带该字段（全 null）。本脚本不动任何已冻结
结论（case_class/severity/S0 一律原样引用），只重建 first_error 金标层：
- ≥2/3 标注者 evidence_id 一致 → fe_gold（consensus；2:1 邻近存疑者标
  check_adjacent 转 Reviewer）；
- ≥2 填写但互异 → dispute（转 Reviewer 逐例裁定）；
- <2 填写 → abstain（除名分母，计入缺失）；
- Good 案例天然无首错（不在分母）；Uncertain ≥2 填写进敏感性口径。

产出（新文件，不覆盖任何历史产物）：
- experiments/m4-gold/GOLD_FE_LABELS.json      （开发主池：v1 + inj）
- experiments/m4-gold/GOLD_FE_HELDOUT.json     （heldout 终检池）
pending Reviewer 的案例在两文件中 fe_status=pending_reviewer，裁定回来后
由 Reviewer 主笔补 fe_gold 并冻结（本脚本不裁定——确定性事实不由票数
推翻，争议也不由作者自裁）。
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "experiments/m4-gold"

BATCHES = {
    "v1": {"votes": GOLD / "votes_full", "labels": "GOLD_V1_LABELS.json"},
    "inj": {"votes": GOLD / "votes_inj", "labels": "GOLD_INJ_LABELS.json"},
    "heldout": {"votes": GOLD / "votes_heldout",
                "labels": "GOLD_HELDOUT_LABELS.json"},
}


def fe_votes_of(consensus: dict) -> dict:
    u = (consensus.get("items") or {}).get("first_error.top") or {}
    return {b: v for b, v in (u.get("votes") or {}).items() if v}


def full_candidates(votes_dir: Path, case_id: str) -> dict:
    out = {}
    for f in sorted((votes_dir / case_id).glob("*.json")):
        v = json.loads(f.read_text())
        fe = v.get("first_error")
        out[f.stem] = fe if isinstance(fe, list) and fe else None
    return out


def classify_fe(votes: dict) -> tuple[str, str | None]:
    """votes={bot: evidence_id}（已剔 null）。返回 (status, fe_gold|None)。"""
    filled = len(votes)
    if filled < 2:
        return ("abstain", None)
    cnt = Counter(votes.values())
    top, n_top = cnt.most_common(1)[0]
    if n_top == filled:
        return ("consensus", top)                    # 全一致（2/2、3/3）
    if n_top >= 2 and filled == 3 and n_top == 2:
        # 2:1 多数： Minority 分歧——预注册 §3 要求 Reviewer 核邻近性
        return ("check_adjacent", top)
    return ("dispute", None)                          # 三家互异


def build(batch_keys: list[str]) -> dict:
    cases = {}
    pending = []
    for bk in batch_keys:
        cfg = BATCHES[bk]
        lab = json.loads((GOLD / cfg["labels"]).read_text())["labels"]
        for f in sorted(cfg["votes"].glob("*.consensus.json")):
            c = json.loads(f.read_text())
            cid = c["case_id"]
            if cid not in lab:
                continue  # 历史旁支案例不在冻结金标内
            votes = fe_votes_of(c)
            status, gold = classify_fe(votes)
            cases[cid] = {
                "batch": bk,
                "case_class": lab[cid]["case_class"],   # 引用冻结结论，不改
                "fe_votes": votes,
                "fe_status": status,
                "fe_gold": gold,
                "candidates": full_candidates(cfg["votes"], cid),
            }
            if status in ("check_adjacent", "dispute"):
                pending.append(cid)
    return {"cases": cases, "pending": pending}


def main() -> None:
    dev = build(["v1", "inj"])
    held = build(["heldout"])

    def summarize(doc: dict, pool: str) -> dict:
        cs = doc["cases"]
        by = Counter((c["case_class"], c["fe_status"]) for c in cs.values())
        denom = [c for c in cs.values()
                 if c["case_class"] in ("Bad", "Improvable")
                 and c["fe_status"] in ("consensus", "check_adjacent")]
        return {"pool": pool, "n_cases": len(cs), "by_class_status": {
            f"{k[0]}/{k[1]}": v for k, v in sorted(by.items())},
            "denominator_Bad_Imp_with_fe": len(denom),
            "pending_reviewer": doc["pending"]}

    for doc, name, pool in [(dev, "GOLD_FE_LABELS.json", "dev"),
                           (held, "GOLD_FE_HELDOUT.json", "heldout")]:
        out = {
            "schema": "m4-gold-fe-v1",
            "built_at": str(date.today()),
            "protocol": "docs/M4_E2_PREREG.md §3（≥2/3 一致=金标；2:1 或互异"
                        "转 Reviewer 裁定；<2 填写=abstain；Good 无错不进分母；"
                        "Uncertain ≥2 填写进敏感性口径）",
            "frozen": False,   # Reviewer 裁定 pending 清零后置 true
            "sources": {k: str(BATCHES[k]["votes"].name) for k in BATCHES},
            "summary": summarize(doc, pool),
            "cases": doc["cases"],
        }
        (GOLD / name).write_text(json.dumps(out, ensure_ascii=False, indent=1))
        print(f"[fe] {name}: {json.dumps(out['summary'], ensure_ascii=False)}")


if __name__ == "__main__":
    main()
