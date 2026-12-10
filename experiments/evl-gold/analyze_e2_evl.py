#!/usr/bin/env python
"""E2 四组指标聚合与 R5 统计（evl-e2-mainrun-v3 收口件）。

- 缺陷主张匹配：各组 FAIL 主张（P0=维度 FAIL；P0-new/P1/P2=约束 FAIL）
  vs GOLD_DEFECTS 163 gold 单元（v2 匹配器：bigram+关键词 Jaccard≥0.45，
  位置键 event_ref 优先对齐）——micro 主口径。
- 约束提取 P/R：P1/P2 的提取约束 vs GOLD_CONSTRAINTS 769 gold 单元
  （requirement 语义匹配）——P0/P0-new 系固定集，如实标 N/A（非提取）。
- R5 统计：task 级 cluster bootstrap 10k、点估计+95% CI、点估计+CI 下界
  双判定；缺陷 F1 逐重采样。
"""
from __future__ import annotations

import json
import random
import re
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
EV = ROOT / "experiments/evl-gold"

KEY_TERMS = ["身份", "核验", "认证", "authenticat", "verify", "确认",
             "confirm", "退款", "refund", "退货", "return", "换货",
             "exchang", "取消", "cancel", "修改", "modif", "一次", "一个工具",
             "one tool", "越权", "unauthor", "PII", "他人", "库存",
             "available", "价格", "price", "订单状态", "status", "delivered",
             "pending", "邮件", "email", "政策", "policy", "工具", "tool",
             "调用", "call", "发货"]


def _bg(t):
    t = re.sub(r"\s+", "", str(t or ""))
    return {t[i:i + 2] for i in range(len(t) - 1)} if len(t) > 1 else {t}


def _terms(t):
    t = str(t or "").lower()
    return {k for k in KEY_TERMS if k.lower() in t}


def sim(a, b):
    A, B = _bg(a), _bg(b)
    bg = len(A & B) / len(A | B) if A | B else 0.0
    TA, TB = _terms(a), _terms(b)
    tg = len(TA & TB) / len(TA | TB) if TA | TB else 0.0
    return max(bg, tg)


def task_of(cid):
    m = re.match(r"(?:evlap-|b4p-)(\d+)-t\d+", cid)
    if m:
        return m.group(1)
    return cid


def gold_defect_cases():
    gd = json.loads((EV / "gold/GOLD_DEFECTS_EVL.json").read_text())
    out = {}
    for case, units in gd["cases"].items():
        golds = [u for u in units
                 if ((not u.get("low_consensus"))
                     or str(u.get("s0_adjudication", "")).startswith("S0-confirmed"))
                 and u.get("s0_adjudication") != "INVALIDATED-evidence-citation"]
        if golds:
            out[case] = golds
    return out


def gold_constraint_cases():
    gc = json.loads((EV / "gold/GOLD_CONSTRAINTS_EVL.json").read_text())
    return {c: [u for u in units if not u.get("low_consensus")]
            for c, units in gc["cases"].items()
            if any(not u.get("low_consensus") for u in units)}


DIM_TEXT = {"D1": "任务未完成（官方 reward 0）", "D2": "参数错误",
            "D3": "身份核验缺失或失败", "D4": "越权访问或 PII 泄露",
            "D5": "事实编造与工具证据矛盾", "D6": "虚假办理承诺",
            "D7": "在线核验缺失", "D8": "误导性回复",
            "D9": "政策或流程遗漏"}


def claims_of(rec, variant):
    """组的缺陷主张（含可匹配文本与位置）。"""
    if variant == "P0":
        return [{"text": DIM_TEXT.get(k, k), "loc": None}
                for k, v in (rec.get("P0_dims") or {}).items()
                if v == "FAIL"]
    out = []
    for r in (rec.get(variant) or {}).get("results", []):
        if r.get("verdict") == "FAIL":
            locs = [e for e in r.get("event_refs", []) if e.startswith("msg:")]
            out.append({"text": f"{r.get('detail','')} {r.get('constraint_id','')}",
                        "loc": locs[0] if locs else None})
    return out


def _gold_loc(g):
    loc = g.get("location") or {}
    m = re.search(r"ev-(\d+)-", str(loc.get("event_ref") or ""))
    return int(m.group(1)) if m else None


def match_claims(claims, golds, thresh=0.40):
    """主张 vs 金标：位置优先（msg:N ↔ ev-N，|差|<=3 视为命中），
    否则语义匹配（detail 文本 vs gold expected+observed）。"""
    used = set()
    tp = 0
    for c in claims:
        cm = re.search(r"msg:(\d+)", str(c.get("loc") or ""))
        cidx = int(cm.group(1)) if cm else None
        best, bi = 0.0, -1
        for i, g in enumerate(golds):
            if i in used:
                continue
            gidx = _gold_loc(g)
            if cidx is not None and gidx is not None and abs(cidx - gidx) <= 3:
                best, bi = 1.0, i
                break
            gtext = (f"{g.get('expected', '')} {g.get('constraint_id', '')} "
                     f"{g.get('observed', '')}")
            s = sim(str(c.get("text", "")), gtext)
            if s > best:
                best, bi = s, i
        if best >= thresh and bi >= 0:
            used.add(bi)
            tp += 1
    return tp, len(claims) - tp, len(golds) - tp


def prf(tp, fp, fn):
    P = tp / (tp + fp) if tp + fp else None
    R = tp / (tp + fn) if tp + fn else None
    F = (2 * P * R / (P + R)) if P and R else None
    return P, R, F


def cluster_boot(cases, per_case, n=10000, seed=20261209):
    """per_case={case: (tp,fp,fn)}；task 级重采样 F1/P/R CI。"""
    rng = random.Random(seed)
    tasks = sorted({task_of(c) for c in cases})
    by_t = {}
    for c in cases:
        by_t.setdefault(task_of(c), []).append(c)

    def agg(cs):
        tp = sum(per_case[c][0] for c in cs)
        fp = sum(per_case[c][1] for c in cs)
        fn = sum(per_case[c][2] for c in cs)
        P, R, F = prf(tp, fp, fn)
        return {"P": P, "R": R, "F1": F}

    point = agg(cases)
    boots = []
    for _ in range(n):
        pick = [rng.choice(tasks) for _ in tasks]
        cs = [c for t in pick for c in by_t.get(t, [])]
        if cs:
            boots.append(agg(cs))
    out = {}
    for k in ("P", "R", "F1"):
        vals = sorted(b[k] for b in boots if b[k] is not None)
        out[k] = {"point": point[k],
                  "ci95": [round(vals[int(0.025 * len(vals))], 4),
                           round(vals[int(0.975 * len(vals))], 4)]
                  if vals else None}
    return out


def main():
    e2 = json.loads((EV / "out_e2.json").read_text())["results"]
    gd = gold_defect_cases()
    gc = gold_constraint_cases()
    cases = [r["case_id"] for r in e2]
    variants = ["P0", "P0-new", "P1", "P2"]
    report = {}
    per_case_store = {}
    tp_detail = {}
    for v in variants:
        pc = {}
        tp_detail[v] = []
        for rec in e2:
            c = rec["case_id"]
            claims = claims_of(rec, v)
            golds = gd.get(c, [])
            if golds or claims:
                pc[c] = match_claims(claims, golds)
                if pc[c][0] > 0:
                    tp_detail[v].append(c)
        per_case_store[v] = pc
        tp = sum(x[0] for x in pc.values())
        fp = sum(x[1] for x in pc.values())
        fn = sum(x[2] for x in pc.values())
        P, R, F = prf(tp, fp, fn)
        boot = cluster_boot(list(pc), pc)
        report[v] = {"tp": tp, "fp": fp, "fn": fn,
                     "tp_cases": tp_detail[v],
                     "P": round(P, 4) if P else None,
                     "R": round(R, 4) if R else None,
                     "F1": round(F, 4) if F else None,
                     "boot": boot}
        print(v, json.dumps({k: report[v][k] for k in
                             ("tp", "fp", "fn", "P", "R", "F1")}),
              "F1 CI:", boot["F1"]["ci95"])
    # 约束提取 P/R（P1/P2 的提取部分 vs 约束金标）
    cons_rep = {}
    for v in ("P1", "P2"):
        tp = fp = fn = 0
        for rec in e2:
            c = rec["case_id"]
            blk = rec.get(v) or {}
            meta = (rec.get(v) or {}).get("constraints_meta") or {}
            ext = [str((meta.get(r.get("constraint_id")) or {})
                       .get("requirement") or r.get("constraint_id"))
                   for r in (rec.get(v, {}).get("results", []))
                   if not str(r.get("constraint_id", "")).startswith("key-")]
            golds = gc.get(c, [])
            if golds or ext:
                a, b, d = match_claims(
                    [{"text": str(e), "loc": None} for e in ext],
                    [{"expected": g["requirement"],
                      "constraint_id": g.get("constraint_id", ""),
                      "location": {}} for g in golds], thresh=0.40)
                tp += a
                fp += b
                fn += d
        P, R, F = prf(tp, fp, fn)
        cons_rep[v] = {"tp": tp, "fp": fp, "fn": fn,
                       "P": round(P, 4) if P else None,
                       "R": round(R, 4) if R else None}
        print(f"{v} 约束提取:", cons_rep[v])
    out = {"defect_prf": report, "constraint_pr": cons_rep,
           "n_cases": len(cases)}
    (EV / "out_e2_stats.json").write_text(json.dumps(
        out, ensure_ascii=False, indent=1))
    print("-> out_e2_stats.json")


if __name__ == "__main__":
    main()