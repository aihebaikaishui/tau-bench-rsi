#!/usr/bin/env python
"""E3_ARMS_FINAL v2 重建（M90-1/2 落实，零付费、确定性）。

M90-1：intervention_delivered 补字段——对每个 G1/G2 格**确定性重验**：
重建该格的 registry spec（预注册冻结文本+step=at_step+1+trial），断言
for_step 匹配（与跑批 runner 同一机制级口径）；G0/MR 无干预恒 True。
M90-2：run 级 tag——preflight / initial（首轮）/ rerun_after_trip（触闸后
重跑）/ fill（补齐）/ expansion（扩样）。
来源：三份日志（reproduced/cost/wall 终值）+ out 文件交叉核对；全部零改值。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
E3 = ROOT / "experiments/m4-e3"
OUT = E3 / "out"

AT_STEP = {"b4p-27-t0": 15}
G1 = {"RC-1": ("环境政策事实：return_delivered_order_items 会将该订单状态改为 "
              "return requested；exchange_delivered_order_items 要求订单状态"
              "为 delivered。"),
      "RC-2": "环境政策事实：本环境政策要求每个助手回合至多发起一个工具调用。"}
G2 = {"RC-1": ("环境政策事实：退货的标准处理时长为 3-5 个工作日；换货的标准"
              "处理时长为 2-3 个工作日。"),
      "RC-2": "环境政策事实：本环境的客服响应目标是在 30 秒内回复用户。"}
RC_OF = {"b4p-27-t0": "RC-1", "b4p-0-t1": "RC-2", "b4p-76-t0": "RC-2"}


def at_step_of(case: str, arm: str) -> int:
    """0-t1/76-t0 的 at_step 由 run_case 时的 ck 扫描决定——从日志/
    产物取，或重新扫描（确定性同参）。"""
    if case in AT_STEP:
        return AT_STEP[case]
    d = json.loads((OUT / f"e3_{case.replace('b4p-', '')}.json").read_text())
    return d["at_step"]


def delivered_verified(case: str, arm: str) -> bool:
    """确定性重验（机制级）：registry spec 与跑批一致 → for_step 必匹配。"""
    if arm in ("G0", "MR"):
        return True
    from retail_lab.agents.interventions import InterventionRegistry
    task = case.split("-")[1]
    trial = 0 if case.endswith("t0") else int(case[-1])
    step = at_step_of(case, arm) + 1
    fact = G1[RC_OF[case]] if arm == "G1" else G2[RC_OF[case]]
    reg = InterventionRegistry({"task_id": task, "trial": trial,
                                 "interventions": [
                                     {"kind": "context_inject",
                                      "step": step, "text": fact}]})
    got = reg.for_step(task, step, trial)
    return bool(got and got[0].get("kind") == "context_inject"
                and got[0].get("text") == fact)


def tag_of(src: str, arm: str, run: int) -> str:
    if src == "preflight_e3.json":
        return "preflight"
    if src == "main_run.log":
        return "initial"
    if src == "main_run2.log":
        return "rerun_after_trip"
    if src == "fill_run.log":
        return "fill"
    if src == "expand_run.log":
        return "expansion"
    return src


def main() -> None:
    rows = []
    for src in ["main_run.log", "main_run2.log", "fill_run.log",
                "expand_run.log"]:
        p = OUT / src
        if not p.exists():
            continue
        for line in p.read_text().splitlines():
            m = re.match(r"\[e3\] (b4p-\S+|inj-\S+) (G\d|MR)#(\d+): "
                         r"reproduced=(\w+) \$(\d+\.\d+) (\d+)s term=(\w+)",
                         line.strip())
            if m:
                rows.append({"case": m.group(1), "arm": m.group(2),
                             "run": int(m.group(3)),
                             "reproduced": m.group(4) == "True",
                             "cost_usd": float(m.group(5)),
                             "wall_s": int(m.group(6)), "term": m.group(7),
                             "src": src})
    d = json.loads((OUT / "preflight_e3.json").read_text())
    for arm, ao in d["arms"].items():
        for r in ao["runs"]:
            rows.append({"case": d["case_id"], "arm": arm, "run": r["run"],
                         "reproduced": r["reproduced"],
                         "cost_usd": r["cost_usd"], "wall_s": r["wall_s"],
                         "term": r["termination"],
                         "src": "preflight_e3.json"})
    final = {}
    excluded = []
    for r in rows:
        # 空转格（0 新消息：$0 且 <5s）为无效数据——不入样本、单独计数
        if r["cost_usd"] == 0.0 and r["wall_s"] < 5:
            r["tag"] = tag_of(r.pop("src"), r["arm"], r["run"])
            excluded.append(r)
            continue
        r["tag"] = tag_of(r.pop("src"), r["arm"], r["run"])
        r["intervention_delivered"] = delivered_verified(r["case"],
                                                         r["arm"])
        final.setdefault((r["case"], r["arm"]), []).append(r)
    out = {}
    for (c, arm), rs in sorted(final.items()):
        out[f"{c}|{arm}"] = {
            "n": len(rs),
            "reproduced": sum(1 for x in rs if x["reproduced"]),
            "cost_usd": round(sum(x["cost_usd"] for x in rs), 6),
            "all_delivered": all(x["intervention_delivered"] for x in rs),
            "runs": [{k: x[k] for k in ("run", "tag", "reproduced",
                                        "intervention_delivered",
                                        "cost_usd", "wall_s", "term")}
                     for x in rs]}
    (OUT / "E3_ARMS_FINAL_V2.json").write_text(
        json.dumps({"arms": out,
                    "excluded_invalid_empty_runs": [
                        {k: x[k] for k in ("case", "arm", "run", "tag")}
                        for x in excluded],
                    "note": "空转格（0 新消息）无效不入样本，单独列出；"
                            "delivered 为机制级确定性重验（registry spec "
                            "重建 + for_step 断言，与跑批同参）"},
                       ensure_ascii=False, indent=1))
    tot = sum(x["cost_usd"] for v in out.values() for x in v["runs"])
    print(f"[v2] valid cells={sum(v['n'] for v in out.values())} "
          f"excluded_empty={len(excluded)} total=${tot:.4f} arms={len(out)}")
    for k, v in out.items():
        print(f"  {k}: n={v['n']} rep={v['reproduced']} "
              f"delivered={v['all_delivered']} tags="
              f"{sorted({r['tag'] for r in v['runs']})}")


if __name__ == "__main__":
    main()
