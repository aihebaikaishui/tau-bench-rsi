#!/usr/bin/env python
"""M4-2 E2 归因器消融 runner（预注册 docs/M4_E2_PREREG.md v1.0）。

臂定义（计划 §7.2，唯一差异=输入信息）：
- R0 = 单失败轨迹（确定性事件编码，无缺陷证据）
- R1 = R0 + 九维/缺陷证据（fusion 缺陷级输出：dev=ev2_r3 round-3 产物，
       heldout=ev2_final k=3 产物——版本差异如实注记，见 RUN_FREEZE.md）
- R2 = R1 + 跨轨迹检索对照（预注册 §4 检索库；单独实现，本文件臂口统一）

归因 LLM：k=1 单调用主口径（预注册 §4 M86-2 决策）；模型 kimi-k3.1
网关（E1 judge 同款），reasoning_effort=none，max_tokens 3072。

账目：逐调用记 cost/latency 进 LEDGER.json；硬停 $20（E2 总）、单例
归因调用 >$0.50 停批（预注册 §7）。key 只从环境变量读，不打印。

用法：
  run_e2.py --preflight          # 5 例 preflight（R1 臂，成本标定+链路验证）
  run_e2.py --arm R1 --pool dev  # 正式跑批（预注册冻结件确认后）
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "upstream" / "tau2-bench" / "src"))

E2 = ROOT / "experiments/m4-e2"
GOLD = ROOT / "experiments/m4-gold"
OUT = E2 / "out"
OUT.mkdir(parents=True, exist_ok=True)

ATTR_PROMPT_VERSION = "m4-attr-e2-v1"
MODEL_ID = "global.moonshotai.kimi-k3.1"
API_BASE = "http://127.0.0.1:8787"
MAX_TOKENS = 3072
REASONING_EFFORT = "none"
PRICING = {"input": 4.0, "output": 20.0, "cache_read": 0.20,
           "cache_write": 5.0}  # per 1M（E1 冻结价目，同源 nine_dim）
HARD_STOP_USD = 20.0
SINGLE_CALL_STOP_USD = 0.50
LEDGER = E2 / "LEDGER.json"

# E1 fusion 产物 → R1 缺陷证据源（预注册 RUN_FREEZE 冻结）
FUSION_SRC = {
    "dev": {  # pool -> (products_file, )
        "v1": GOLD / "ev2_r3/ev2_real_results.json",
        "inj": GOLD / "ev2_r3/ev2_inj_results.json",
    },
    "heldout": {
        "heldout": GOLD / "batch3/ev2_final/ev2_final_results.json",
    },
}
PKG_DIR = {
    "v1": GOLD / "packages_full",
    "inj": GOLD / "packages_inj",
    "heldout": GOLD / "packages_heldout",
}
POOL_BATCHES = {"dev": ["v1", "inj"], "heldout": ["heldout"]}


def _env_prep():
    """网关口令：kare_harness/.env（网关以此启动），DSH secret 兜底；不打印。"""
    key = os.environ.get("DSH_SECRET_KARE_GATEWAY_KEY", "").strip()
    env_file = Path("/Users/ghhe/Projects/my_github/kare_harness/.env")
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("KARE_GATEWAY_KEY="):
                cand = line.split("=", 1)[1].strip().strip('"\'')
                if cand:
                    key = cand
                break
    if not key:
        raise SystemExit("缺 KARE_GATEWAY_KEY（.env / DSH secret 均无）")
    os.environ["KARE_GATEWAY_KEY"] = key
    return key


def cost_of(usage: dict) -> float:
    if not usage:
        return 0.0
    inp = usage.get("prompt_tokens") or 0
    out = usage.get("completion_tokens") or 0
    det = usage.get("prompt_tokens_details") or {}
    cached = (det.get("cached_tokens") if isinstance(det, dict) else None) \
        or usage.get("cache_read_input_tokens") or 0
    write = (det.get("cache_write_tokens") if isinstance(det, dict) else None) \
        or usage.get("cache_creation_input_tokens") or 0
    uncached = max(0, inp - cached - write)
    return (uncached * PRICING["input"] + cached * PRICING["cache_read"]
            + write * PRICING["cache_write"] + out * PRICING["output"]) / 1e6


def call_attr(system: str, user: str) -> tuple[str, dict, float]:
    import httpx
    body = {"model": MODEL_ID, "max_tokens": MAX_TOKENS, "system": system,
            "messages": [{"role": "user", "content": user}],
            "reasoning_effort": REASONING_EFFORT}
    t0 = time.time()
    r = httpx.post(API_BASE.rstrip("/") + "/v1/messages", json=body,
                   timeout=600,
                   headers={"x-api-key": os.environ["KARE_GATEWAY_KEY"],
                            "anthropic-version": "2023-06-01"})
    r.raise_for_status()
    data = r.json()
    text = "".join(b.get("text", "") for b in data.get("content", [])
                   if b.get("type") == "text")
    u = data.get("usage") or {}
    usage = {"prompt_tokens": u.get("input_tokens"),
             "completion_tokens": u.get("output_tokens"),
             "cache_read_input_tokens": u.get("cache_read_input_tokens") or 0,
             "cache_creation_input_tokens":
                 u.get("cache_creation_input_tokens") or 0}
    return text, usage, time.time() - t0


def strip_fence(t: str) -> str:
    import re
    t = (t or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\n?", "", t)
        t = re.sub(r"\n?```$", "", t)
    return t.strip()


SYSTEM_PROMPT = f"""[{ATTR_PROMPT_VERSION}] M4 归因器 rubric（计划 §3.1–§3.4）：
- 从目标缺陷逆向追溯输入的轨迹事件（按 evidence_id 引用），结合正向传播，定位与缺陷有关的最早可观察错误（不是任意最早异常）。
- 一级编码：C 上下文（C1 缺失/歧义 C2 知识 C3 检索 C4 历史状态丢失 C5 Skill C6 冲突/截断）；T 工具（T1 缺失 T2 选择 T3 参数 T4 Schema T5 执行 T6 结果/解析）；V 验证纠正（V1 维度缺失 V2 漏检 V3 误判 V4 纠正策略 V5 引入新错 V6 未重验）；M 模型（M1 意图 M2 推理 M3 指令遵循 M4 工具调用 M5 长上下文 M6 输出不稳定）；O 其他（O1 Runtime O2 状态编排 O3 外部异常 O4 数据/评估器 O5 User Simulator O6 未知/复合）。
- 优先可验证的 C/T/V；证据明确的 O 可直接识别；不轻易归 M；无法判断 abstain 并给 O6。
- 不可观察的内部推理不能当作证据；只能引用给定 evidence_id。
- 多标签允许主根因、次根因、纠错失败并存；多个合理首错保留候选并按 rank 排序，不强造唯一答案。
- 输出契约：first_error_candidates 必须至少 1 条、rank 从 1 连续编号；若确实无法定位任何可观察错误，给出最接近的可观察事件作为候选、primary_cause 给 O6 并在 rationale 说明 abstain——候选留空即违规。
- 输出必含可证伪的 falsifiable_prediction。
- 输出 JSON（且仅 JSON）：{{
  "attribution_id": "attr-<case_id>",
  "defect_ids": [],
  "run_id": "<case_id>",
  "first_error_candidates": [{{"event_id": "<evidence_id>", "rank": 1, "rationale": "...", "evidence_refs": ["<evidence_id>"]}}],
  "propagation_edges": [["<evidence_id>", "<evidence_id>"]],
  "primary_cause": "<C1..O6>",
  "secondary_causes": ["<C1..O6>"],
  "supporting_evidence": ["<evidence_id>"],
  "counter_evidence": ["<evidence_id>"],
  "confidence": 0.0,
  "falsifiable_prediction": "...",
  "intervention_proposal": "..."
}}"""


def build_user(cid: str, evidence: list[dict], defects: list[dict],
               related: str = "") -> str:
    lines = [f"案例 {cid}。轨迹事件（evidence_id 唯一，只能引用这些）："]
    for e in evidence:
        lines.append(f"- [{e['evidence_id']}] role={e.get('role')} "
                     f"content={str(e.get('content'))[:600]!r} "
                     f"tool_calls={e.get('tool_calls')} "
                     f"tool_call_id={e.get('tool_call_id')} "
                     f"tool_error={e.get('tool_error')}")
    if defects:
        lines.append("九维/缺陷证据（评测器输出，供逆向追溯锚定）：")
        for d in defects:
            lines.append(f"- {d['dimension']} verdict={d['verdict']} "
                         f"severity={d.get('severity')} "
                         f"evidence_refs={d.get('evidence_refs')} "
                         f"note={str(d.get('note'))[:300]!r}")
    else:
        lines.append("（无缺陷证据：仅凭轨迹定位最早可观察错误）")
    if related:
        lines.append("跨轨迹对照（只提假设，不作因果定论；不同配置差异仅用于修正假设）：")
        lines.append(related)
    lines.append("请按 system rubric 输出归因 JSON。")
    return "\n".join(lines)


def defects_of(row: dict) -> list[dict]:
    """fusion 产物行 → 缺陷事实（FAIL 维 + judge FAIL + 升级缺陷）。"""
    out = []
    for dim, d in (row.get("fused_dims") or {}).items():
        if d.get("verdict") == "FAIL":
            rec = {"dimension": dim, "verdict": "FAIL",
                   "severity": d.get("severity"),
                   "evidence_refs": d.get("evidence_refs") or [],
                   "note": ""}
            subs = [s for s in (d.get("subcriteria") or [])
                    if s.get("verdict") == "FAIL"]
            rec["note"] = "; ".join(
                f"{s.get('sub_id')}:{str(s.get('note'))[:120]}"
                for s in subs) or "dim FAIL"
            out.append(rec)
    return out


def load_pool(pool: str) -> dict:
    """pool -> {cid: {batch, package, fusion_row}}。"""
    spec = {}
    for bk in POOL_BATCHES[pool]:
        prod = json.loads(FUSION_SRC[pool][bk].read_text())
        rows = {r["case_id"]: r for r in prod["results"]}
        for f in sorted(PKG_DIR[bk].glob("*.json")):
            cid = f.stem
            if cid in rows:
                spec[cid] = {"batch": bk,
                             "package": json.loads(f.read_text()),
                             "fusion_row": rows[cid]}
    return spec


def fe_gold_of(cid: str, pool: str) -> dict | None:
    name = "GOLD_FE_LABELS.json" if pool == "dev" else "GOLD_FE_HELDOUT.json"
    d = json.loads((GOLD / name).read_text())
    return d["cases"].get(cid)


# ---------- R2 跨轨迹检索（预注册 §4 检索库；RUN_FREEZE v1.0 §3）----------
# 库=gold-v1/gold-inj 全案例包 + 其 case_class（其他案例金标可作筛选/对照；
# 目标案例自身金标绝不入输入——泄漏即 BLOCKER）。检索优先级（§3.3）：
# 同任务 Good → 同任务其他 → 同 task_type Good；确定性结构化筛选，cap=2。


def _lib_entry(f: Path, labels: dict) -> dict | None:
    d = json.loads(f.read_text())
    cid = f.stem
    if cid not in labels:
        return None
    return {"cid": cid,
            "task_id": str((d.get("task") or {}).get("id")),
            "task_type": d.get("task_type"),
            "case_class": labels[cid]["case_class"],
            "package": d}


def load_library() -> list[dict]:
    lib = []
    for pkg_dir, lab_file in [("packages_full", "GOLD_V1_LABELS.json"),
                              ("packages_inj", "GOLD_INJ_LABELS.json")]:
        labels = json.loads((GOLD / lab_file).read_text())["labels"]
        for f in sorted((GOLD / pkg_dir).glob("*.json")):
            e = _lib_entry(f, labels)
            if e:
                lib.append(e)
    return lib


def related_of(cid: str, case: dict, library: list[dict]) -> str:
    """确定性检索：同任务 Good/Bad → 同 task_type Good，cap 2。"""
    pkg = case["package"]
    task_id = str((pkg.get("task") or {}).get("id"))
    ttype = pkg.get("task_type")
    same_task = [e for e in library
                 if e["task_id"] == task_id and e["cid"] != cid]
    # 优先同任务 Good（§3.3 层 1）
    picks = [e for e in same_task if e["case_class"] == "Good"][:2]
    if not picks:
        picks = [e for e in same_task if e["case_class"] != "Good"][:1]
    if not picks:
        picks = [e for e in library
                 if e["task_type"] == ttype and e["case_class"] == "Good"
                 and e["cid"] != cid][:1]
    lines = []
    for e in picks:
        cls = "成功（Good）" if e["case_class"] == "Good" \
            else f"对照（{e['case_class']}）"
        lines.append(f"### 对照轨迹 {e['cid']}（同任务 {task_id}，结局 {cls}）"
                     f"——只提假设，不作因果定论：")
        for ev in e["package"]["evidence"][:30]:
            lines.append(f"- [{ev['evidence_id']}] {ev.get('role')}: "
                         f"{str(ev.get('content'))[:200]!r} "
                         f"tool_calls={ev.get('tool_calls')}")
    return "\n".join(lines)


def record_ledger(cid: str, arm: str, usage: dict, cost: float,
                  latency: float, status: str = "ok") -> None:
    led = json.loads(LEDGER.read_text()) if LEDGER.exists() else {"calls": []}
    led["calls"].append({
        "ts": datetime.now(timezone.utc).isoformat(),
        "case_id": cid, "arm": arm, "model": MODEL_ID,
        "prompt_version": ATTR_PROMPT_VERSION, "usage": usage,
        "cost_usd": round(cost, 7), "latency_s": round(latency, 1),
        "status": status})
    LEDGER.write_text(json.dumps(led, ensure_ascii=False, indent=1))
    spent = sum(c["cost_usd"] for c in led["calls"])
    print(f"[e2] {cid} {arm} [{status}]: ${cost:.4f} {latency:.0f}s "
          f"ledger=${spent:.4f}")
    if spent > HARD_STOP_USD:
        raise SystemExit(f"[e2] HARD STOP ledger ${spent:.4f} > ${HARD_STOP_USD}")


def run_case(cid: str, arm: str, pool: str, case: dict) -> dict:
    from retail_lab.m4_attributor.event_index import build_from_package
    from retail_lab.m4_attributor.output import LLMAttributor

    evidence = case["package"]["evidence"]
    defects = defects_of(case["fusion_row"]) if arm in ("R1", "R2") else []
    related = ""
    if arm == "R2":
        related = related_of(cid, case, run_case._library)
    user = build_user(cid, evidence, defects, related)

    def fn(index, defs):
        text, usage, lat = call_attr(SYSTEM_PROMPT, user)
        fn._raw, fn._usage, fn._lat = text, usage, lat
        raw = json.loads(strip_fence(text))
        raw.setdefault("attribution_id", f"attr-{cid}")
        raw.setdefault("run_id", cid)
        return raw

    index = build_from_package(evidence)
    attr = LLMAttributor(fn)
    t0 = time.time()
    try:
        out = attr.run(index, defects)      # 契约校验（§3.4）
    except (ValueError, KeyError, json.JSONDecodeError) as e:
        # 输出契约失败：付费如实入账（void），保留原始文本供归因，不静默丢
        cost = cost_of(getattr(fn, "_usage", {}))
        record_ledger(cid, arm, getattr(fn, "_usage", {}),
                      cost, time.time() - t0,
                      status=f"contract_fail:{type(e).__name__}")
        raw_text = getattr(fn, "_raw", None)
        (OUT / f"void_{cid}_{arm}.txt").write_text(raw_text or "")
        return {"case_id": cid, "arm": arm, "status": "contract_fail",
                "error": str(e),
                "cost_usd": round(cost, 7)}
    usage = getattr(fn, "_usage", {})
    cost = cost_of(usage)
    if cost > SINGLE_CALL_STOP_USD:
        raise SystemExit(f"[e2] 单例停批 {cid} ${cost:.4f} > "
                         f"${SINGLE_CALL_STOP_USD}")
    record_ledger(cid, arm, usage, cost, time.time() - t0)
    return {"case_id": cid, "arm": arm,
            "first_error_candidates": [
                {"event_id": c.event_id, "rank": c.rank}
                for c in out.first_error_candidates],
            "primary_cause": out.primary_cause,
            "secondary_causes": out.secondary_causes,
            "propagation_edges": [list(e) for e in out.propagation_edges],
            "falsifiable_prediction": out.falsifiable_prediction,
            "cost_usd": round(cost, 7), "usage": usage}


def pick_preflight(pool: str = "dev") -> list[str]:
    """确定性选取 5 例：v1 Bad×2 + v1 Imp×1 + inj Bad×1 + inj Imp×1（均 consensus）。"""
    d = json.loads((GOLD / "GOLD_FE_LABELS.json").read_text())["cases"]
    def first(bk, cls, n, acc):
        got = [cid for cid, c in sorted(d.items())
               if c["batch"] == bk and c["case_class"] == cls
               and c["fe_status"] == "consensus" and cid not in acc]
        acc.extend(got[:n])
    acc: list[str] = []
    first("v1", "Bad", 2, acc); first("v1", "Improvable", 1, acc)
    first("inj", "Bad", 1, acc); first("inj", "Improvable", 1, acc)
    return acc


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preflight", action="store_true")
    ap.add_argument("--arm", choices=["R0", "R1", "R2"])
    ap.add_argument("--pool", choices=["dev", "heldout"], default="dev")
    ap.add_argument("--cases", default="")   # 逗号分隔，覆盖自动选取
    args = ap.parse_args()
    _env_prep()
    pool = args.pool
    if args.preflight:
        arm = "R1"
        cids = (args.cases.split(",") if args.cases else pick_preflight(pool))
    else:
        if not args.arm:
            raise SystemExit("--arm 必填（R0/R1/R2）")
        arm = args.arm
        cids = (args.cases.split(",") if args.cases else None)
    cases = load_pool(pool)
    if cids is None:
        cids = sorted(cases)
    if args.arm == "R2" or (args.preflight and False):
        run_case._library = load_library()
    tag = "preflight" if args.preflight else f"{arm}_{pool}"
    out_path = OUT / f"{tag}.json"
    # 增量持久化：每例跑完立即合并落盘（防中断丢失已付结果）
    res = []
    if out_path.exists():
        prev = json.loads(out_path.read_text())
        if prev.get("arm") == arm and prev.get("pool") == pool:
            res = prev["results"]
    def persist():
        out_path.write_text(json.dumps(
            {"arm": arm, "pool": pool, "n": len(res),
             "prompt_version": ATTR_PROMPT_VERSION, "model": MODEL_ID,
             "results": res}, ensure_ascii=False, indent=1))

    for cid in cids:
        if any(r.get("case_id") == cid for r in res):
            continue                       # 幂等：已有结果不重跑
        rec = run_case(cid, arm, pool, cases[cid])
        fe = fe_gold_of(cid, pool)
        if (fe and fe["fe_status"] in ("consensus", "adjudicated")
                and rec.get("first_error_candidates")):
            ranked = [c["event_id"] for c in rec["first_error_candidates"]]
            gold_list = fe.get("fe_gold_candidates") or [fe["fe_gold"]]
            rec["fe_check"] = {"gold": fe["fe_gold"],
                               "gold_candidates": gold_list,
                               "top1": ranked[0] == fe["fe_gold"],
                               "top3": bool(set(ranked[:3]) & set(gold_list))}
            print(f"[e2]   fe gold={fe['fe_gold']} top1={rec['fe_check']['top1']}"
                  f" top3={rec['fe_check']['top3']}")
        res.append(rec)
        persist()
    spent = sum(r.get("cost_usd", 0) for r in res)
    print(f"[e2] DONE {tag}: n={len(res)} cost=${spent:.4f} -> {out_path}")


if __name__ == "__main__":
    main()
