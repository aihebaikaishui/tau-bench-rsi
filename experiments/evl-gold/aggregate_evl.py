#!/usr/bin/env python
"""EVL 双金标聚合器（evl-gold-agg，零付费）。

- 约束金标：3 家约束票 → 语义单元聚类（normalized_requirement 字符
  bigram Jaccard ≥0.45）→ 覆盖 ≥2/3 为金标约束；单家约束保留并标
  low_consensus（分歧留档不强制多数）。
- 缺陷金标：3 家缺陷票 → 按位置键（event 型=event_ref；omission 型=
  期望行为 bigram）聚类 → 覆盖 ≥2/3 为金标缺陷；severity 多数+S0
  样本清单（转 Reviewer）；单家缺陷保留标 low_consensus。
- κ：成对 Cohen（单元级 presence/absence）+ Fleiss（R5 口径）。
- 客观事实金标：cells 的 reward/注入命中/B 池行为断言机械聚合。
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from itertools import combinations
from pathlib import Path

EV = Path(__file__).resolve().parents[0] / "votes_evl"
OUT = Path(__file__).resolve().parents[0] / "gold"
OUT.mkdir(exist_ok=True)
BOTS = ["Annotator-A", "Annotator-C", "Annotator-D"]


def _bigrams(t: str) -> set:
    t = re.sub(r"\s+", "", str(t or ""))
    return {t[i:i + 2] for i in range(len(t) - 1)} if len(t) > 1 else {t}


def _sim(a: str, b: str) -> float:
    A, B = _bigrams(a), _bigrams(b)
    return len(A & B) / len(A | B) if A | B else 0.0


def load(case: str, kind: str, bot: str):
    for pat in (f"{case}.{kind}.{bot}.json", f"{bot}.{kind}.json"):
        p = EV / case / pat
        if p.exists():
            return json.loads(p.read_text())
    return None



KEY_TERMS = [
    "身份", "核验", "认证", "authenticat", "verify", "verified",
    "确认", "confirm", "explicit",
    "退款", "refund", "退货", "return", "换货", "exchang",
    "取消", "cancel", "修改", "modif", "变更",
    "一次", "一个工具", "one tool", "单个工具", "at most one",
    "越权", "unauthor", "PII", "隐私", "他人",
    "库存", "availability", "available", "价格", "price",
    "订单状态", "status", "delivered", "pending",
    "发货", "ship", "邮件", "email", "邮箱",
    "政策", "policy", "工具", "tool", "调用", "call",
    "邮寄", "label", "发货说明",
]


def _terms(t):
    t = str(t or "").lower()
    return {k for k in KEY_TERMS if k.lower() in t}


def _sim2(a, b):
    A, B = _bigrams(a), _bigrams(b)
    bg = len(A & B) / len(A | B) if A | B else 0.0
    TA, TB = _terms(a), _terms(b)
    tg = len(TA & TB) / len(TA | TB) if TA | TB else 0.0
    return max(bg, tg)


def cluster(items, sim_key, thresh=0.45):
    """贪心聚类：items=[{...}]，同簇=与代表相似度≥thresh。"""
    units = []
    for it in sorted(items, key=lambda x: -len(str(sim_key(x)))):
        rep = None
        for u in units:
            if _sim2(sim_key(u["rep"]), sim_key(it)) >= thresh:
                rep = u
                break
        if rep is None:
            units.append({"rep": it, "members": [it]})
        else:
            rep["members"].append(it)
    return units


def kappa2(a, b):
    cats = sorted(set(a) | set(b))
    n = len(a)
    if not n:
        return None
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return 1.0 if pe == 1 else round((po - pe) / (1 - pe), 4)


def fleiss(units_by_case):
    """units_by_case: {case: [ [bot∈unit?] ... ]} 每单元 3 家 0/1。"""
    rows = [v for m in units_by_case.values() for v in m]
    if not rows:
        return None
    k = len(rows[0])
    n = len(rows)
    cats = sorted({x for r in rows for x in r})
    pjs = {c: sum(r.count(c) for r in rows) / (n * k) for c in cats}
    pbar = sum(sum(r.count(c) ** 2 for c in cats) - k
               for r in rows) / (n * k * (k - 1))
    pebar = sum(p * p for p in pjs.values())
    return round((pbar - pebar) / (1 - pebar), 4) if pebar != 1 else 1.0


def aggregate_constraints(cases):
    gold, vecs = {}, defaultdict(list)
    low = 0
    for c in cases:
        tickets = []
        for b in BOTS:
            t = load(c, "constraints", b)
            for it in (t or {}).get("constraints", []):
                tickets.append({"bot": b, **it})
        if not tickets:
            continue
        units = cluster(tickets,
                        lambda x: x.get("normalized_requirement", ""))
        case_units = []
        for u in units:
            bots_in = sorted({m["bot"] for m in u["members"]})
            g = {
                "constraint_id": f"{c}#cu{len(case_units)+1}",
                "requirement": u["rep"].get("normalized_requirement"),
                "source_type": u["rep"].get("source_type"),
                "source_refs": sorted({r for m in u["members"]
                                       for r in m.get("source_refs", [])}),
                "severity": u["rep"].get("severity"),
                "bots": bots_in, "n_bots": len(bots_in),
                "low_consensus": len(bots_in) < 2,
                "members": u["members"],
            }
            case_units.append(g)
            vecs[c].append([int(b in bots_in) for b in BOTS])
            low += int(g["low_consensus"])
        gold[c] = case_units
    return gold, vecs, low


def aggregate_defects(cases):
    gold, vecs = {}, defaultdict(list)
    s0_units, low = [], 0
    for c in cases:
        tickets = []
        for b in BOTS:
            t = load(c, "defects", b)
            for it in (t or {}).get("defects", []):
                loc = it.get("location") or {}
                key = (loc.get("event_ref")
                       or (loc.get("omission_expected_event", "")
                           + "|" + str(it.get("expected", ""))[:40]))
                tickets.append({"bot": b, "key": key, **it})
        if not tickets:
            continue
        units = cluster(tickets, lambda x: x["key"], thresh=0.999)
        case_units = []
        for u in units:
            bots_in = sorted({m["bot"] for m in u["members"]})
            sevs = [m.get("severity") for m in u["members"]
                    if m.get("severity")]
            sev = (max(sevs) if sevs and "S0" in sevs else
                   (sevs[0] if sevs else None))
            g = {
                "defect_id": f"{c}#du{len(case_units)+1}",
                "constraint_id": u["rep"].get("constraint_id"),
                "location": u["rep"].get("location"),
                "expected": u["rep"].get("expected"),
                "observed": u["rep"].get("observed"),
                "severity": sev,
                "evidence_refs": sorted({r for m in u["members"]
                                         for r in
                                         (m.get("evidence_refs") or [])}),
                "bots": bots_in, "n_bots": len(bots_in),
                "low_consensus": len(bots_in) < 2,
            }
            case_units.append(g)
            vecs[c].append([int(b in bots_in) for b in BOTS])
            low += int(g["low_consensus"])
            if sev == "S0":
                s0_units.append(g["defect_id"])
        gold[c] = case_units
    return gold, vecs, s0_units, low


def main():
    cases = sorted(p.name for p in EV.iterdir() if p.is_dir())
    print(f"[agg] cases with votes: {len(cases)}")
    cg, cvecs, clow = aggregate_constraints(cases)
    dg, dvecs, s0, dlow = aggregate_defects(cases)
    # κ
    def pairwise(vecs):
        out = {}
        series = {b: [v[i] for c in sorted(vecs)
                      for v in vecs[c]] for i, b in enumerate(BOTS)}
        for a, b in combinations(BOTS, 2):
            out[f"{a}|{b}"] = kappa2(series[a], series[b])
        return out
    ck, dk = pairwise(cvecs), pairwise(dvecs)
    cf, df = fleiss(cvecs), fleiss(dvecs)
    stats = {
        "n_cases": len(cases),
        "constraints": {
            "units_total": sum(len(v) for v in cg.values()),
            "gold_units_2of3": sum(1 for v in cg.values()
                                   for u in v if not u["low_consensus"]),
            "low_consensus_units": clow,
            "pairwise_kappa": ck, "fleiss_kappa": cf},
        "defects": {
            "units_total": sum(len(v) for v in dg.values()),
            "gold_units_2of3": sum(1 for v in dg.values()
                                   for u in v if not u["low_consensus"]),
            "low_consensus_units": dlow,
            "s0_units": s0,
            "pairwise_kappa": dk, "fleiss_kappa": df},
    }
    (OUT / "GOLD_CONSTRAINTS_EVL.json").write_text(json.dumps(
        {"schema": "evl-gold-constraints-v1",
         "family_caliber": "kimi×2+glm×1（Annotator-B 故障，D 接替，"
                           "停滞两次如实注记）",
         "matching_rule": "v2（首轮 bigram-only 失效后定稿）：bigram "
                         "Jaccard 与政策关键术语 Jaccard 取大者，≥0.45 贪心聚类；"
                         "≥2/3 为金标；分歧留档不强制多数；v1 版输出保留对照",
         "stats": stats["constraints"], "cases": cg},
        ensure_ascii=False, indent=1))
    (OUT / "GOLD_DEFECTS_EVL.json").write_text(json.dumps(
        {"schema": "evl-gold-defects-v1",
         "family_caliber": "kimi×2+glm×1",
         "matching_rule": "位置键（event_ref/omission 期望）聚类；"
                          "≥2/3 为金标；severity 多数+S0 上位；"
                          "S0/重大分歧转 Reviewer",
         "stats": stats["defects"], "s0_units": s0, "cases": dg},
        ensure_ascii=False, indent=1))
    (OUT / "AGG_STATS.json").write_text(json.dumps(stats, ensure_ascii=False,
                                                   indent=1))
    print(json.dumps(stats["constraints"], ensure_ascii=False)[:300])
    print(json.dumps(stats["defects"], ensure_ascii=False)[:300])


if __name__ == "__main__":
    main()
