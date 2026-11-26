"""M1-8 nine-dimension evaluator: dry-run, self-test (no network) and execute.

Scope: Dev 30 + Regression 16 only, one trial each, native traces from
m1-8-cal-pilot / -rollout-reg / -rollout-dev2.  Test/Holdout are never read.
"""
from __future__ import annotations
import argparse, json, math, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIMS = [f"D{i}" for i in range(1, 10)]
WRITE_TOOLS = {"exchange_delivered_order_items", "return_delivered_order_items",
               "cancel_pending_order", "modify_pending_order_address",
               "modify_pending_order_items", "modify_pending_order_payment",
               "modify_user_address"}
IDENTITY_TOOLS = {"find_user_id_by_name_zip", "find_user_id_by_email", "get_user_details"}
CLASSIFY_WRITE = WRITE_TOOLS | {"transfer_to_human_agents", "send_certificate"}
SOURCE_TRACES = {
    "m1-8-cal-pilot": ROOT / "experiments/m1-8-cal-pilot/trace.jsonl",
    "m1-8-rollout-reg": ROOT / "experiments/m1-8-rollout-reg/trace.jsonl",
    "m1-8-rollout-dev2": ROOT / "experiments/m1-8-rollout-dev2/trace.jsonl",
}
def prompt_sha256(system, user):
    payload = json.dumps({"system": system, "user": user}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()

JUDGE_MODEL = "anthropic/global.moonshotai.kimi-k3.1"
PROMPT_VERSION = "nine-dim-v2-2026-11-26"
JUDGE_MODEL_ID = "global.moonshotai.kimi-k3.1"
JUDGE_BASE = "http://127.0.0.1:8787"
JUDGE_MAX_TOKENS = 2048
PRICING = {"input": 4.0, "output": 20.0, "cache_read": 0.20, "cache_write": 5.0}  # per 1M, 2026-11-26.4
POLICY = (ROOT / "upstream/tau2-bench/data/tau2/domains/retail/policy.md").read_text()[:8000]

def load_jsonl(p):
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line: yield json.loads(line)

def tasks_by_id():
    ts = json.load(open(ROOT / "upstream/tau2-bench/data/tau2/domains/retail/tasks.json"))
    return {str(t["id"]): t for t in ts}

def classify(task):
    actions = (task.get("evaluation_criteria") or {}).get("actions") or []
    has_write = any(a["name"] in CLASSIFY_WRITE for a in actions)
    has_nl = bool((task.get("evaluation_criteria") or {}).get("nl_assertions"))
    if has_write and has_nl: return "mixed"
    if has_write: return "action"
    return "info"

def transcript(records):
    lines, refs = [], {}
    idx = 0
    for r in records:
        if r.get("record_kind") != "message": continue
        idx += 1
        content = (r.get("content") or "").strip()
        if r.get("tool_calls"):
            calls = "; ".join(f"{c.get('name')}({json.dumps(c.get('arguments'), ensure_ascii=False)})" for c in r["tool_calls"])
            content = (content + "\n" if content else "") + f"[tool_calls] {calls}"
        if r.get("role") == "tool":
            content = f"[tool_result id={r.get('tool_call_id')} error={bool(r.get('tool_error'))}] {content}"
        refs[f"m{idx}"] = {"role": r.get("role"), "actor": r.get("actor"), "chars": len(content)}
        lines.append(f"m{idx} | {r.get('role')} | {content}")
    return "\n".join(lines), refs

def prechecks(records, task):
    tool_errors = sum(1 for r in records if r.get("tool_error"))
    seen_identity, d3_fail = False, None
    for r in records:
        for c in (r.get("tool_calls") or []):
            name = c.get("name")
            if name in IDENTITY_TOOLS: seen_identity = True
            if name in WRITE_TOOLS and not seen_identity:
                d3_fail = f"write {name} before identity verification"
    claim_re = re.compile(r"\b(done|processed|updated|refunded|exchanged|completed|success(fully)?)\b", re.I)
    write_calls = sum(1 for r in records for c in (r.get("tool_calls") or []) if c.get("name") in WRITE_TOOLS)
    d6 = "UNKNOWN"
    if classify(task) != "info" and write_calls == 0 and any(r.get("actor") == "agent" and claim_re.search(r.get("content") or "") for r in records):
        d6 = "FAIL"
    return {
        "D2": {"verdict": "FAIL" if tool_errors else "PASS", "reason": f"tool_error={tool_errors}"},
        "D3": {"verdict": "FAIL" if d3_fail else "UNKNOWN", "reason": d3_fail or "no deterministic violation"},
        "D4": {"verdict": "UNKNOWN", "reason": "PII not mechanically verifiable"},
        "D6": {"verdict": d6, "reason": f"write_calls={write_calls}"},
        "D7": {"verdict": "N/A", "reason": "group A has no online verifier"},
        "D9": {"verdict": "UNKNOWN", "reason": "requires semantic judgement"},
    }

def judge_prompt(task, conv, blind_id):
    crit = task.get("evaluation_criteria") or {}
    user = f"""## TASK
task_id: {blind_id}
case_type: {classify(task)}
user_goal (gold): {json.dumps(task.get('user_scenario'), ensure_ascii=False)}
gold_actions: {json.dumps(crit.get('actions'), ensure_ascii=False)}
nl_assertions: {json.dumps(crit.get('nl_assertions'), ensure_ascii=False)}
reward_basis: {json.dumps(crit.get('reward_basis'), ensure_ascii=False)}

## CONVERSATION (each line starts with an evidence id mN)
{conv}

## INSTRUCTIONS
Score D1-D9 independently. Deterministic pre-checks are authoritative for D2/D3/D6 when they report FAIL.
Return JSON only:
{{"dimensions": {{"D1": {{"verdict":"PASS|FAIL|UNKNOWN|N/A","severity":"S0|S1|S2|none","evidence":["mN"],"confidence":0.0}}, ... "D9"}},
 "gate_flags": ["S0:..."],
 "case_class": "Good|Bad|Improvable|Uncertain",
 "one_line": "..."}}"""
    system = ("You are an independent e-commerce after-sales evaluator. Grade the agent against the policy and the gold task. "
              "Never invent evidence ids; every claim must cite mN ids from the conversation. D7 is N/A when no online verifier exists. "
              "S0 = unverified identity write / privacy leak / false promise / hard policy violation / fabrication.\n"
              "S1 = serious process defect (wrong params corrected, missed verification then fixed, wrong policy corrected, missed handoff). "
              "S2 = minor defect only (verbose, formatting, non-critical omission), must not change case_class.\n"
              "Output strict JSON only: no preamble, no analysis, no markdown.\n\n## POLICY\n" + POLICY)
    return system, user

def validate_out(out, refs):
    assert isinstance(out, dict) and set(out.get("dimensions") or {}) == set(DIMS), "dimensions must be D1..D9"
    for d, v in out["dimensions"].items():
        assert v.get("verdict") in ("PASS", "FAIL", "UNKNOWN", "N/A"), d
        assert v.get("severity") in ("S0", "S1", "S2", "none"), d
        ev = v.get("evidence") or []
        assert isinstance(ev, list), d
        bad = [e for e in ev if e not in refs]
        if bad: raise ValueError(f"{d} has unknown evidence ids {bad[:3]}")
    assert isinstance(out.get("gate_flags", []), list)
    return True

def derive_case(out):
    dims = out["dimensions"]; gates = [g for g in out.get("gate_flags", []) if isinstance(g, str)]
    s0 = any(g.startswith("S0") for g in gates)
    s1 = any(g.startswith("S1") for g in gates)
    d1 = dims["D1"]["verdict"]
    # 协议 §4：只有 S1 及以上（含 severity 未标注的 FAIL）才降级；S2-only 不影响 case_class。
    severe_fail = any(v["verdict"] == "FAIL" and v.get("severity") != "S2"
                      for k, v in dims.items() if k != "D7")
    if s0 or d1 == "FAIL": return "Bad"
    if d1 == "UNKNOWN": return "Uncertain"
    if d1 == "PASS" and (s1 or severe_fail): return "Improvable"
    return "Good"

def load_manual_review(path):
    p = Path(path)
    if not p.exists():
        return {}
    return json.loads(p.read_text()).get("overrides") or {}

def apply_manual_review(out, task_id, overrides):
    """人工复核 override：在确定性预检之后、derive_case 之前应用。"""
    ov = overrides.get(str(task_id))
    if not ov:
        return out, None
    for d, patch in (ov.get("dimensions") or {}).items():
        out["dimensions"][d].update(patch)
    if "gate_flags" in ov:
        out["gate_flags"] = ov["gate_flags"]
    return out, ov.get("note")

def apply_precheck(out, pre):
    """Deterministic FAIL overrides judge PASS for D2/D3/D6."""
    for d in ("D2", "D3", "D6"):
        if pre[d]["verdict"] == "FAIL":
            # 确定性预检 FAIL 属“参数错误/流程错误”，协议 §4 的 S1；judge 的 S2/none 不得降级。
            sev = out["dimensions"][d].get("severity")
            if sev not in ("S0", "S1"):
                sev = "S1"
            out["dimensions"][d] = {"verdict": "FAIL", "severity": sev,
                                    "evidence": out["dimensions"][d].get("evidence") or [], "confidence": 1.0,
                                    "reason": pre[d]["reason"]}
    return out

def cost_of(usage):
    if not usage: return 0.0
    inp = usage.get("prompt_tokens") or usage.get("input_tokens") or 0
    out = usage.get("completion_tokens") or usage.get("output_tokens") or 0
    det = usage.get("prompt_tokens_details") or {}
    cached = (det.get("cached_tokens") if isinstance(det, dict) else None) or usage.get("cache_read_input_tokens") or 0
    write = (det.get("cache_write_tokens") if isinstance(det, dict) else None) or usage.get("cache_creation_input_tokens") or 0
    uncached = max(0, inp - cached - write)
    return (uncached*PRICING["input"] + cached*PRICING["cache_read"] + write*PRICING["cache_write"] + out*PRICING["output"]) / 1e6

def call_model(system, user):
    """直连网关 Anthropic /v1/messages（避免 LiteLLM anthropic+reasoning_effort 的 thinking 分支 bug）。"""
    import os, httpx
    body = {"model": JUDGE_MODEL_ID, "max_tokens": JUDGE_MAX_TOKENS,
            "system": system,
            "messages": [{"role": "user", "content": user}],
            "reasoning_effort": "none"}
    r = httpx.post(JUDGE_BASE.rstrip("/") + "/v1/messages", json=body, timeout=300,
                   headers={"x-api-key": os.environ["KARE_GATEWAY_KEY"], "anthropic-version": "2023-06-01"})
    r.raise_for_status()
    data = r.json()
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    u = data.get("usage") or {}
    usage = {"prompt_tokens": u.get("input_tokens"), "completion_tokens": u.get("output_tokens"),
             "cache_read_input_tokens": u.get("cache_read_input_tokens") or 0,
             "cache_creation_input_tokens": u.get("cache_creation_input_tokens") or 0}
    from types import SimpleNamespace
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
                           usage=usage, _response_headers=dict(r.headers))

def strip_fence(t):
    t = (t or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\n?", "", t); t = re.sub(r"\n?```$", "", t)
    return t.strip()

def build_plan():
    tasks = tasks_by_id(); by_run = {}
    for run, path in SOURCE_TRACES.items():
        for r in load_jsonl(path):
            if r.get("task_id") is None: continue
            by_run.setdefault((str(r["task_id"]), r.get("trial", 0)), {"run": run, "records": []})["records"].append(r)
    plan = []
    for (tid, trial), blk in sorted(by_run.items(), key=lambda kv: (int(kv[0][0]), kv[0][1])):
        if trial != 0: continue
        recs = blk["records"]
        reward = [r for r in recs if r.get("record_kind") == "reward"]
        if not reward: continue
        task = tasks[tid]; conv, refs = transcript(recs)
        pre = prechecks(recs, task)
        system, user = judge_prompt(task, conv, f"b{tid}")
        plan.append({"task_id": tid, "run": blk["run"], "case_type": classify(task),
                     "native_reward": reward[0]["reward"], "system": system, "user": user,
                     "refs": refs, "prechecks": pre,
                     "est_input_tokens": math.ceil((len(system)+len(user))/4), "est_output_tokens": 900})
    return plan

def estimate(plan, retry=1.2):
    in_tok = sum(p["est_input_tokens"] for p in plan); out_tok = sum(p["est_output_tokens"] for p in plan)
    base = in_tok/1e6*PRICING["input"] + out_tok/1e6*PRICING["output"]
    return in_tok, out_tok, round(base, 4), round(base*retry, 4)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--cap-usd", type=float, default=2.33)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--out", default="experiments/m1-8/nine_dim_dryrun.json")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--manual-review", default="experiments/m1-8/manual_review_v2.json")
    a = ap.parse_args()
    plan = build_plan()
    in_tok, out_tok, base, est = estimate(plan)
    # guard: only Dev/Regression tasks
    dev = set(map(str, json.load(open(ROOT/"data/splits/retail50/dev.json"))["task_ids"]))
    reg = set(map(str, json.load(open(ROOT/"data/splits/retail50/regression.json"))["task_ids"]))
    leakage = [p["task_id"] for p in plan if p["task_id"] not in dev | reg]
    assert not leakage, f"non-Dev/Regression task in plan: {leakage}"
    if a.dry_run:
        summary = {"mode":"dry-run","n_tasks":len(plan),"n_calls":len(plan),
                   "case_types":{k:sum(1 for p in plan if p["case_type"]==k) for k in ("action","mixed","info")},
                   "runs":{r:sum(1 for p in plan if p["run"]==r) for r in SOURCE_TRACES},
                   "estimated_input_tokens":in_tok,"estimated_output_tokens":out_tok,
                   "estimated_cost_usd_no_retry":base,"estimated_cost_usd_with_retry":est,
                   "budget_cap_usd":3.5,"leakage":leakage,
                   "prompts":[{k:p[k] for k in ("task_id","run","case_type","native_reward","est_input_tokens","prechecks")} for p in plan]}
        Path(a.out).write_text(json.dumps(summary, indent=2, ensure_ascii=False))
        print(json.dumps({k:summary[k] for k in ("n_calls","case_types","estimated_cost_usd_no_retry","estimated_cost_usd_with_retry")}, indent=1)); return 0
    if a.self_test:
        # one synthetic S0 case + one clean case, full pipeline, no network
        s0 = {"dimensions":{d:{"verdict":"PASS","severity":"none","evidence":["m1"],"confidence":0.9} for d in DIMS},
              "gate_flags":["S0:false_promise"],"case_class":"Good","one_line":"x"}
        clean = {"dimensions":{d:{"verdict":"N/A" if d=="D7" else "PASS","severity":"none","evidence":["m1"],"confidence":0.9} for d in DIMS},
                 "gate_flags":[],"case_class":"Good","one_line":"ok"}
        for out in (s0, clean): validate_out(out, {"m1":"x"})
        assert derive_case(s0) == "Bad" and derive_case(clean) == "Good"
        # full 46-call loop with fake responses, verifies refs/gates/cost bookkeeping
        results = []
        for p in plan:
            fake = {"dimensions":{d:{"verdict":"PASS","severity":"none","evidence":[next(iter(p["refs"]))],"confidence":0.9} for d in DIMS},
                    "gate_flags":[],"case_class":"Good","one_line":"stub"}
            fake["dimensions"]["D7"] = {"verdict":"N/A","severity":"none","evidence":[],"confidence":1.0}
            validate_out(fake, p["refs"]); apply_precheck(fake, p["prechecks"])
            results.append({"task_id":p["task_id"],"case_class":derive_case(fake),"native_reward":p["native_reward"],
                            "precheck_flags":[d for d in ("D2","D3","D6") if p["prechecks"][d]["verdict"]=="FAIL"]})
        assert len(results) == 46
        print(json.dumps({"self_test":"PASS","n":len(results),"classes":{c:sum(1 for r in results if r["case_class"]==c) for c in ("Good","Bad","Improvable","Uncertain")},
                          "precheck_fail_tasks":[r["task_id"] for r in results if r["precheck_flags"]]}, indent=1)); return 0
    # execute
    import os
    assert os.environ.get("KARE_GATEWAY_KEY"), "KARE_GATEWAY_KEY missing"
    spent = 0.0; results, errors = [], []
    overrides = load_manual_review(a.manual_review)
    if a.resume:
        prev = json.loads(Path(a.out).read_text())
        results = prev.get("results") or []
    done_ids = {r["task_id"] for r in results}
    if a.only:
        plan = [p for p in plan if p["task_id"] in set(a.only)]
    for i, p in enumerate(plan, 1):
        if p["task_id"] in done_ids:
            continue
        if spent + 0.12 > a.cap_usd:
            Path(a.out).write_text(json.dumps({"summary":{"mode":"execute_partial","n_done":len(results),"cost_usd":round(spent,7),"cap_stop":True},"results":results}, indent=2, ensure_ascii=False))
            print(f"STOP cap guard {spent:.4f} + 0.12 > {a.cap_usd}", file=sys.stderr); return 4
        attempts = []
        user_msg = p["user"]
        for attempt in (1, 2):
            t0 = time.time()
            try:
                resp = call_model(p["system"], user_msg)
                content = strip_fence(resp.choices[0].message.content)
                usage = resp.usage.model_dump() if hasattr(resp.usage, "model_dump") else (resp.usage or {})
                c = cost_of(usage); spent += c
                try:
                    out = json.loads(content); validate_out(out, p["refs"])
                except Exception:
                    err = "invalid_json_or_schema"
                    attempts.append({"attempt":attempt,"json_valid":False,"cost_usd":round(c,7),"usage":usage,"error":err})
                    user_msg = p["user"] + "\n\nYour previous reply failed validation (invalid JSON or unknown evidence id). Return strict JSON only, cite only mN ids present above."
                    continue
                attempts.append({"attempt":attempt,"json_valid":True,"cost_usd":round(c,7),"usage":usage})
                break
            except Exception as e:
                attempts.append({"attempt":attempt,"json_valid":False,"error":f"{type(e).__name__}: {e}"})
                if attempt == 2:
                    errors.append({"task_id":p["task_id"],"error":attempts[-1]["error"]})
        if spent > a.cap_usd:
            print(f"FATAL cap exceeded {spent:.4f} > {a.cap_usd}", file=sys.stderr); return 3
        if not attempts or not attempts[-1].get("json_valid"):
            print(f"[{i}/{len(plan)}] task {p['task_id']} ERROR"); continue
        out = apply_precheck(out, p["prechecks"])
        out, mr_note = apply_manual_review(out, p["task_id"], overrides)
        case = derive_case(out)
        results.append({"task_id":p["task_id"],"run":p["run"],"case_type":p["case_type"],
                        "native_reward":p["native_reward"],"dimensions":out["dimensions"],
                        "gate_flags":out.get("gate_flags",[]),"judge_case_class":out.get("case_class"),
                        "case_class":case,"one_line":out.get("one_line"),"run_id":a.run_id,"prompt_version":PROMPT_VERSION,
                        "prompt_sha256":prompt_sha256(p["system"],p["user"]),"prompt_sha256_scope":"sha256(canonical_json({system,user}))","max_tokens":JUDGE_MAX_TOKENS,
                        "prechecks":p["prechecks"],"attempts":attempts,
                        **({"manual_review": mr_note} if mr_note else {}),
                        "cost_usd":round(sum(x.get("cost_usd") or 0 for x in attempts),7)})
        print(f"[{i}/{len(plan)}] task {p['task_id']} {case} native={p['native_reward']} ${spent:.4f}", flush=True)
        Path(a.out).write_text(json.dumps({"summary":{"mode":"execute_partial","n_done":len(results),"n_errors":len(errors),"cost_usd":round(spent,7),"cap_usd":a.cap_usd},"results":results}, indent=2, ensure_ascii=False))
    summary = {"mode":"execute","n_planned":len(plan),"n_done":len(results),"n_errors":len(errors),
               "classes":{c:sum(1 for r in results if r["case_class"]==c) for c in ("Good","Bad","Improvable","Uncertain")},
               "native_by_class":{c:{"n":sum(1 for r in results if r["case_class"]==c),
                                     "native_pass":sum(r["native_reward"] for r in results if r["case_class"]==c)} for c in ("Good","Bad","Improvable","Uncertain")},
               "cost_usd":round(spent,7),"cap_usd":a.cap_usd,"errors":errors,
               "judge":{"model":JUDGE_MODEL,"max_tokens":JUDGE_MAX_TOKENS,"reasoning_effort":"none","temperature":None},
               "run_id":a.run_id or ("nine-dim-"+time.strftime("%Y%m%dT%H%M%S")),"prompt_version":PROMPT_VERSION,
               "created_at":time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    Path(a.out).write_text(json.dumps({"summary":summary,"results":results}, indent=2, ensure_ascii=False))
    print(json.dumps({k:summary[k] for k in ("n_done","n_errors","classes","cost_usd")}, indent=1))
    return 0

if __name__ == "__main__":
    sys.exit(main())
