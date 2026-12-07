#!/usr/bin/env python
"""E2 统计分析：主指标 Top-1/Top-3、4 预注册主比较配对差、任务级 cluster
bootstrap 10k 95% CI、Holm 校正、敏感性口径、探索性 L1/L2 分布。
口径（docs/M4_E2_PREREG.md §5 + 冻结件）：Top-1=rank 首位==fe_gold；
Top-3=模型前三 ∩ fe_gold_candidates（裁定保留的排序金标候选）。
"""
from __future__ import annotations

import json
import random
from collections import Counter
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E2 = ROOT / "experiments/m4-e2"
GOLD = ROOT / "experiments/m4-gold"
NBOOT = 10_000
SEED = 20261207


def load(path):
    return json.loads(Path(path).read_text())


def fe_of(cid, pool):
    f = "GOLD_FE_LABELS.json" if pool == "dev" else "GOLD_FE_HELDOUT.json"
    return load(GOLD / f)["cases"][cid]


def task_of(cid, pkg_dir):
    """cluster=底层任务 id（b4p-<task>-t<trial>→<task>；inj 用包 task.id）。"""
    if cid.startswith("b4p-"):
        return cid.rsplit("-t", 1)[0]
    p = load(GOLD / pkg_dir / f"{cid}.json")
    return "inj-" + str((p.get("task") or {}).get("id"))


def arm_results(arm, pool="dev"):
    """返回 {cid: rec}，R1 dev 合并 preflight 复用 5 例。"""
    recs = {}
    for f in ([f"{arm}_{pool}.json"] if arm != "R1" or pool != "dev"
              else ["preflight.json", "R1_dev.json"]):
        p = E2 / "out" / f
        if p.exists():
            for r in load(p)["results"]:
                if r.get("status") != "contract_fail":
                    recs.setdefault(r["case_id"], r)
    return recs


def score(rec, fe):
    if not rec.get("first_error_candidates"):
        return None, None      # 契约失败/无候选：不入分母（有效覆盖单列）
    ranked = [c["event_id"] for c in rec["first_error_candidates"]]
    gold_list = fe.get("fe_gold_candidates") or [fe["fe_gold"]]
    return ranked[0] == fe["fe_gold"], bool(set(ranked[:3]) & set(gold_list))


def paired_stats(a, b, clusters, nboot=NBOOT):
    """a,b={cid:0/1} 同案例配对；cluster bootstrap 差值 CI + 双侧 p。"""
    common = sorted(set(a) & set(b))
    diffs = {c: a[c] - b[c] for c in common}
    mean = sum(diffs.values()) / len(common)
    rng = random.Random(SEED)
    cl = sorted(set(clusters[c] for c in common))
    by_cl = {}
    for c in common:
        by_cl.setdefault(clusters[c], []).append(c)
    boots = []
    for _ in range(nboot):
        pick = [rng.choice(cl) for _ in cl]
        cs = [c for k in pick for c in by_cl[k]]
        boots.append(sum(diffs[c] for c in cs) / len(cs))
    boots.sort()
    lo, hi = boots[int(0.025 * nboot)], boots[int(0.975 * nboot)]
    p = 2 * min(sum(1 for x in boots if x <= 0), sum(1 for x in boots if x >= 0)) / nboot
    return {"mean_diff": mean, "ci95": [round(lo, 4), round(hi, 4)],
            "p_boot": min(p, 1.0), "n": len(common)}


def holm(pvals):
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    m = len(pvals)
    adj = [0.0] * m
    prev = 0.0
    for rank, i in enumerate(order):
        v = min(1.0, (m - rank) * pvals[i])
        prev = max(prev, v)
        adj[i] = prev
    return adj


def main():
    out = {}
    fe_dev = load(GOLD / "GOLD_FE_LABELS.json")["cases"]
    fe_held = load(GOLD / "GOLD_FE_HELDOUT.json")["cases"]
    main_ids = [c for c, v in fe_dev.items() if v["in_main_denominator"]]
    sens_ids = [c for c, v in fe_dev.items()
                if not v["in_main_denominator"] and v.get("fe_gold")]

    arms = {a: arm_results(a) for a in ("R0", "R1", "R2")}
    clusters = {cid: task_of(cid, "packages_full" if not cid.startswith("inj-")
                            else "packages_inj") for cid in fe_dev}

    # 主指标
    for a, recs in arms.items():
        t1 = [score(recs[c], fe_dev[c])[0] for c in main_ids
              if c in recs and score(recs[c], fe_dev[c])[0] is not None]
        t3 = [score(recs[c], fe_dev[c])[1] for c in main_ids
              if c in recs and score(recs[c], fe_dev[c])[0] is not None]
        cov = sum(1 for c in main_ids if c in recs
                  and recs[c].get("first_error_candidates"))
        out[a] = {"top1": sum(t1) / len(t1), "top3": sum(t3) / len(t3),
                  "n_scored": len(t1), "coverage": f"{cov}/{len(main_ids)}"}
        print(a, out[a])

    # 4 主比较（配对差 + cluster bootstrap + Holm）
    comps = {}
    idx = {"top1": 0, "top3": 1}
    for metric in ("top1", "top3"):
        for hi, lo in (("R1", "R0"), ("R2", "R1")):
            a = {c: int(score(arms[hi][c], fe_dev[c])[idx[metric]])
                 for c in main_ids if c in arms[hi]
                 and score(arms[hi][c], fe_dev[c])[0] is not None}
            b = {c: int(score(arms[lo][c], fe_dev[c])[idx[metric]])
                 for c in main_ids if c in arms[lo]
                 and score(arms[lo][c], fe_dev[c])[0] is not None}
            comps[f"{hi}-{lo}:{metric}"] = paired_stats(a, b, clusters)
    pvals = [v["p_boot"] for v in comps.values()]
    for (k, v), padj in zip(comps.items(), holm(pvals)):
        v["p_holm"] = round(padj, 4)
        print(k, v)

    # 敏感性（Uncertain/Good 有 fe_gold）
    sens = {}
    for a, recs in arms.items():
        rows = [score(recs[c], fe_dev[c]) for c in sens_ids if c in recs]
        rows = [r for r in rows if r[0] is not None]
        sens[a] = {"n": len(rows),
                   "top1": sum(r[0] for r in rows) / len(rows) if rows else None,
                   "top3": sum(r[1] for r in rows) / len(rows) if rows else None}
    out["sensitivity"] = sens
    print("sensitivity", sens)

    # heldout 终检（R1）
    held_recs = arm_results("R1", "heldout")
    held_ids = [c for c, v in fe_held.items() if v["in_main_denominator"]]
    rows = [score(held_recs[c], fe_held[c]) for c in held_ids if c in held_recs]
    rows = [r for r in rows if r[0] is not None]
    out["heldout_R1"] = {
        "n": len(rows),
        "top1": sum(r[0] for r in rows) / len(rows) if rows else None,
        "top3": sum(r[1] for r in rows) / len(rows) if rows else None}
    # heldout miss 明细
    miss = [c for c in held_ids if c in held_recs
            and score(held_recs[c], fe_held[c])[0] is not None
            and not score(held_recs[c], fe_held[c])[0]]
    out["heldout_R1"]["top1_miss"] = miss
    print("heldout_R1", out["heldout_R1"])

    # 探索性：L1/L2 编码分布与跨臂一致性（无金标，仅描述）
    exp = {}
    for a, recs in arms.items():
        l1 = Counter(recs[c]["primary_cause"] for c in main_ids
                     if c in recs and recs[c].get("primary_cause"))
        exp[a] = dict(l1)
    out["exploratory_L1_dist"] = exp
    agree = sum(1 for c in main_ids if c in arms["R1"] and c in arms["R2"]
                and arms["R1"][c].get("primary_cause")
                and arms["R1"][c]["primary_cause"] == arms["R2"][c]["primary_cause"])
    out["exploratory_L1_R1R2_agreement"] = f"{agree}/{len(main_ids)}"
    print("exploratory", exp, out["exploratory_L1_R1R2_agreement"])

    # R1 miss 清单（失败分析素材）
    out["R1_miss"] = {"top1": [c for c in main_ids if c in arms["R1"]
                              and score(arms["R1"][c], fe_dev[c])[0] is not None
                              and not score(arms["R1"][c], fe_dev[c])[0]],
                      "top3": [c for c in main_ids if c in arms["R1"]
                               and score(arms["R1"][c], fe_dev[c])[0] is not None
                               and not score(arms["R1"][c], fe_dev[c])[1]]}
    print("R1 miss", out["R1_miss"])
    Path(E2 / "out" / "E2_STATS.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print("-> out/E2_STATS.json")


if __name__ == "__main__":
    main()
