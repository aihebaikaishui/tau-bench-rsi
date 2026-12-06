#!/usr/bin/env python
"""M4-1 EV0：旧评测器（nine_dim 冻结版）按历史原样跑 B4+ 30 真实参考案例。

EV0 逻辑零改动（experiments/m2-5/nine_dim_m2.py 导入的 m1-8 管线：
transcript/prechecks(D7 强制 N/A 原样)/judge_prompt/call_model/derive_case/
JSON 重试 1 次）。唯一改动是输入垫片：30 案例（10 任务×3 trial）从案例包
构造 message+reward 记录（与 nine_dim_m2 C 臂「轻量 schema」同型先例）。
judge=kimi-k3.1/3072 原样；计费入 E1 台账。
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
M2 = ROOT / "experiments/m2-5/nine_dim_m2.py"
spec = importlib.util.spec_from_file_location("nd_m2", M2)
nd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nd)
m1 = nd.m1
nd.patch_globals()          # JUDGE_MAX_TOKENS=3072 / PROMPT_VERSION=m2-nine-dim-v1

import sys as _s0
OUT = (ROOT / "experiments/m4-gold/ev0_inj"
       if len(_s0.argv) > 1 else ROOT / "experiments/m4-gold/ev0")
OUT.mkdir(exist_ok=True)
CAP_USD = 8.0


def build_records():
    recs = []
    for p in sorted((ROOT / "experiments/m4-gold/packages_full").glob("b4p-*.json")):
        c = json.loads(p.read_text())
        task, tr = c["case_id"].split("b4p-")[1].split("-t")
        for e in c["evidence"]:
            role = e["role"]
            if role not in ("assistant", "user", "tool"):
                continue          # 系统注入消息不进九维 transcript（m1 原样口径）
            rec = {"record_kind": "message", "task_id": task, "trial": int(tr),
                   "role": role, "actor": {"assistant": "agent",
                   "user": "user_simulator", "tool": "environment"}[role],
                   "content": e["content"], "tool_calls": e.get("tool_calls"),
                   "tool_call_id": e.get("tool_call_id")}
            recs.append(rec)
        cell = json.loads((ROOT / "experiments/m4-gold/collection/cells"
                           / f"b4plus-{task}-t{tr}.json").read_text())
        recs.append({"record_kind": "reward", "task_id": task, "trial": int(tr),
                     "reward": cell["reward"]})
    return recs


def main():
    recs = build_records()
    tasks = m1.tasks_by_id()
    by_case = {}
    for r in recs:
        by_case.setdefault((str(r["task_id"]), r.get("trial", 0)), []).append(r)
    plan = []
    for (tid, tr), rr in sorted(by_case.items()):
        reward = [x for x in rr if x.get("record_kind") == "reward"]
        assert reward, (tid, tr)
        task = tasks[tid]
        conv, refs = m1.transcript(rr)
        pre = nd.rewrite_precheck_d7(m1.prechecks(rr, task))   # D7 强制 N/A 原样
        system, user = m1.judge_prompt(task, conv, f"b{tid}")
        plan.append({"case_id": f"b4p-{tid}-t{tr}", "task_id": tid, "trial": tr,
                     "case_type": m1.classify(task),
                     "native_reward": reward[0]["reward"],
                     "system": system, "user": user, "refs": refs,
                     "prechecks": pre,
                     "est_input_tokens": (len(system) + len(user) + 3) // 4})
    print(f"[ev0] plan n={len(plan)} est_input_tokens="
          f"{sum(p['est_input_tokens'] for p in plan)}")

    out_path = OUT / "ev0_results.json"
    results, spent = [], 0.0
    if out_path.exists():
        prev = json.loads(out_path.read_text())
        results = prev.get("results") or []
        spent = float(prev.get("summary", {}).get("cost_usd") or 0)
    done = {r["case_id"] for r in results}
    errors, retries = [], 0
    for p in plan:
        if p["case_id"] in done:
            continue
        if spent + 0.16 > CAP_USD:
            print(f"[ev0] STOP cap guard {spent:.4f}+0.16 > {CAP_USD}")
            break
        attempts, user_msg = [], p["user"]
        rec = None
        for attempt in (1, 2):
            try:
                resp = m1.call_model(p["system"], user_msg)
                content = m1.strip_fence(resp.choices[0].message.content)
                usage = dict(resp.usage) if isinstance(resp.usage, dict) \
                    else getattr(resp.usage, "__dict__", {})
                c = m1.cost_of(usage)
                spent += c
                try:
                    out = json.loads(content)
                    m1.validate_out(out, p["refs"])
                except Exception as e:
                    attempts.append({"attempt": attempt, "json_valid": False,
                                     "cost_usd": round(c, 7), "usage": usage,
                                     "error": f"{type(e).__name__}: {e}"})
                    user_msg = p["user"] + ("\n\nYour previous reply failed "
                                 "validation (invalid JSON or unknown evidence "
                                 "id). Return strict JSON only, cite only mN "
                                 "ids present above.")
                    if attempt == 1:
                        retries += 1
                    continue
                attempts.append({"attempt": attempt, "json_valid": True,
                                 "cost_usd": round(c, 7), "usage": usage})
                derived = m1.derive_case(out)
                rec = {"case_id": p["case_id"], "task_id": p["task_id"],
                       "trial": p["trial"], "native_reward": p["native_reward"],
                       "judge": out, "derived": derived,
                       "prechecks": p["prechecks"], "attempts": attempts}
                results.append(rec)
                print(f"[ev0] {p['case_id']}: dims={derived.get('case','?')} "
                      f"n_def={len(derived.get('defects',[]))} ${c:.4f}")
                break
            except Exception as e:
                errors.append({"case_id": p["case_id"], "attempt": attempt,
                               "error": f"{type(e).__name__}: {e}"})
                if attempt == 1:
                    time.sleep(2)
                else:
                    print(f"[ev0] {p['case_id']} FAILED: {e}")
        summary = {"n": len(results), "cost_usd": round(spent, 7),
                   "retries": retries, "errors": len(errors),
                   "prompt_version": m1.PROMPT_VERSION if hasattr(m1, "PROMPT_VERSION")
                                     else nd.m1.PROMPT_VERSION,
                   "judge_max_tokens": 3072}
        out_path.write_text(json.dumps({"summary": summary, "results": results,
                                        "error_log": errors}, ensure_ascii=False,
                                       indent=1))
    print(f"[ev0] DONE n={len(results)}/{len(plan)} spent=${spent:.4f} "
          f"retries={retries} errors={len(errors)}")
    return 0 if not errors or len(results) == len(plan) else 1


if __name__ == "__main__":
    sys.exit(main())
