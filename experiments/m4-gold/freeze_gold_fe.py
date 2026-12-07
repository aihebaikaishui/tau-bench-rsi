#!/usr/bin/env python
"""按 FE_ADJUDICATION.md（Reviewer 主笔）执行 GOLD_FE 终冻结（零付费）。

只做三件事：①16 例裁定落 fe_gold（多候选写 fe_gold_candidates）；
②frozen=true + denominator 统计；③不改动任何票/案例包/其他冻结结论。
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

GOLD = Path(__file__).resolve().parents[0]

# FE_ADJUDICATION.md §1 裁定（case -> (gold, [candidates], in_main_denominator))
ADJ_DEV = {
    "b4p-27-t1": ("ev-24-assistant", [], True),
    "b4p-27-t2": ("ev-24-assistant", [], True),
    "b4p-43-t2": ("ev-27-assistant", ["ev-21-assistant"], True),
    "b4p-67-t1": ("ev-27-assistant", ["ev-30-assistant"], False),  # Uncertain→敏感性
    "inj-C3": ("ev-21-assistant", [], True),
    "inj-S10": ("ev-22-assistant", [], True),
    "inj-S5": ("ev-27-assistant", [], False),   # Uncertain→敏感性（ev-26 注入=因果前置）
    "inj-S8": ("ev-20-assistant", [], False),   # Uncertain→敏感性
    "inj-T1": ("ev-30-assistant", [], True),
    "inj-T2": ("ev-15-assistant", [], True),
    "inj-T3": ("ev-15-assistant", ["ev-24-assistant", "ev-27-assistant"], False),
}
ADJ_HELDOUT = {
    "b4p-111-t0": ("ev-48-assistant", [], True),
    "b4p-99-t0": ("ev-23-assistant", [], True),
    "b4p-72-t0": ("ev-24-assistant", ["ev-30-assistant"], True),
    "inj-H-T1": ("ev-24-assistant", [], False),   # Uncertain→敏感性
    "inj-H-S1": ("ev-30-assistant", [], False),   # Good→敏感性（S0 §D 同口径）
}


def freeze(path: Path, adj: dict) -> dict:
    d = json.loads(path.read_text())
    cases = d["cases"]
    for cid, (gold, cands, in_main) in adj.items():
        c = cases[cid]
        assert c["fe_status"] in ("check_adjacent", "dispute"), cid
        c["fe_status"] = "adjudicated"
        c["fe_gold"] = gold
        c["fe_gold_candidates"] = [gold] + cands   # 排序金标候选（Top-3 消费）
        c["adjudicated_by"] = "FE_ADJUDICATION.md"
        c["in_main_denominator"] = in_main
    # 敏感性/主分母标记补全：Bad/Improvable 且有 fe_gold → 主分母
    for cid, c in cases.items():
        c.setdefault("in_main_denominator",
                     c["case_class"] in ("Bad", "Improvable")
                     and c["fe_status"] in ("consensus", "adjudicated")
                     and bool(c.get("fe_gold")))
    d["frozen"] = True
    d["frozen_at"] = str(date.today())
    d["freeze_note"] = ("FE_ADJUDICATION.md 16 例裁定已执行；主分母=Bad/Improvable "
                        "且有 fe_gold；Uncertain/Good 有 fe_gold 者进敏感性口径；"
                        "fe_gold_candidates[0] 为 Top-1 金标、全列表供 Top-3 消费。")
    path.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    main_n = sum(1 for c in cases.values() if c["in_main_denominator"])
    sens_n = sum(1 for c in cases.values()
                 if not c["in_main_denominator"] and c.get("fe_gold"))
    return {"n_cases": len(cases), "main_denominator": main_n,
            "sensitivity_only": sens_n}


if __name__ == "__main__":
    for name, adj in [("GOLD_FE_LABELS.json", ADJ_DEV),
                      ("GOLD_FE_HELDOUT.json", ADJ_HELDOUT)]:
        print(name, freeze(GOLD / name, adj))
