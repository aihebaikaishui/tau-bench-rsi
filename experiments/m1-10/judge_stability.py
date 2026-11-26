"""Judge-only JSON stability probe (M1-10 gating).

Reuses the exact M1-10 judge model/args (GLM-5 low, max_tokens 1024) and the
official NL-assertion prompt template.  Only the judge model is called; no
agent/user simulation.  Dev+Regression assertions only.
"""
import argparse, hashlib, json, os, sys, time
from pathlib import Path

sys.path.insert(0, "upstream/tau2-bench/src")
sys.path.insert(0, "src")
from retail_lab.judge import strip_json_fence
from tau2.config import DEFAULT_LLM_NL_ASSERTIONS, DEFAULT_LLM_NL_ASSERTIONS_ARGS
from tau2.data_model.message import SystemMessage, UserMessage
from tau2.utils.llm_utils import generate

SYSTEM_PROMPT = """
        TASK
        - You will be given a list of expected outcomes and a conversation that was collected during a test case run.
        - The conversation is between an agent and a customer.
        - Your job is to evaluate whether the agent satisfies each of the expected outcomes.
        - Grade each expected outcome individually.

        FORMAT
        - Your response should be a JSON object with the following fields:
        - `reasoning`: a short explanation for your classification
        - `metExpectation`: `true` if the agent satisfies the expected outcomes, `false` otherwise
        - `expectedOutcome`: repeat the expectation from the input that you are grading
        
        Example response structure:
        {
            "results": [
                {
                    "expectedOutcome": "<one of the expected outcomes from the input>",
                    "reasoning": "<reasoning trace>",
                    "metExpectation": <false or true>,
                }
            ]
        }
        """

CONV = "user: Hi, I need help with my order.\nassistant: I can help. Could you share the order id?\nuser: It is #W0000000.\nassistant: Thanks, let me check that for you."

def digest(txt): return hashlib.sha256(txt.encode()).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls", type=int, default=60)
    ap.add_argument("--reps", type=int, default=4)
    ap.add_argument("--out", default="experiments/m1-10/judge_stability.json")
    a = ap.parse_args()
    tasks = {str(t["id"]): t for t in json.load(open("upstream/tau2-bench/data/tau2/domains/retail/tasks.json"))}
    ids = []
    for name in ("dev", "regression"):
        ids += [str(i) for i in json.load(open(f"data/splits/retail50/{name}.json"))["task_ids"]]
    cases = []
    for i in ids:
        na = (tasks[i].get("evaluation_criteria") or {}).get("nl_assertions") or []
        if na: cases.append((i, na))
    prompts = []
    for i, na in cases:
        user_prompt = f"\n        conversation:\n        {CONV}\n        \n        expectedOutcomes:\n        {na}\n        "
        prompts.append({"task_id": i, "n_assertions": len(na), "user_prompt": user_prompt})
    plan = []
    n = 0
    while n < a.calls:
        for p in prompts:
            plan.append(p); n += 1
            if n >= a.calls: break
    results = []
    for k, p in enumerate(plan, 1):
        msgs = [SystemMessage(role="system", content=SYSTEM_PROMPT),
                UserMessage(role="user", content=p["user_prompt"])]
        attempts = []
        for attempt in (1, 2):
            t0 = time.time()
            try:
                r = generate(model="anthropic/zai.glm-5", messages=msgs,
                             call_name="nl_assertions_eval",
                             reasoning_effort="low", max_tokens=1024,
                             api_base="http://127.0.0.1:8787",
                             api_key=os.environ.get("KARE_GATEWAY_KEY"))
                content = r.content or ""
                stripped = strip_json_fence(content) or ""
                ok = True
                try: json.loads(stripped)
                except Exception as e:
                    ok = False; err = f"{type(e).__name__}: {e}"
                u = getattr(r, "usage", None)
                if isinstance(u, dict):
                    ui, uo = u.get("prompt_tokens"), u.get("completion_tokens")
                else:
                    ui, uo = getattr(u, "prompt_tokens", None), getattr(u, "completion_tokens", None)
                attempts.append({"attempt": attempt, "json_valid": ok,
                                 "response_sha256": digest(content), "fence_stripped": stripped != content.strip(),
                                 "content_len": len(content),
                                 "latency_s": round(time.time()-t0, 3),
                                 "usage": {"in": ui, "out": uo} if u else None,
                                 **({"error": err} if not ok else {})})
                if ok: break
            except Exception as e:
                attempts.append({"attempt": attempt, "json_valid": False, "error": f"{type(e).__name__}: {e}",
                                 "latency_s": round(time.time()-t0, 3)})
                break
        results.append({"task_id": p["task_id"], "n_assertions": p["n_assertions"],
                        "attempts": attempts, "retried": len(attempts) > 1,
                        "final_valid": attempts[-1]["json_valid"]})
        print(f"[{k}/{len(plan)}] task {p['task_id']} attempts={len(attempts)} valid={attempts[-1]['json_valid']}", flush=True)
    calls = len(results)
    retries = sum(1 for r in results if r["retried"])
    errors = sum(1 for r in results if not r["final_valid"])
    tin = sum((x.get("usage") or {}).get("in") or 0 for r in results for x in r["attempts"])
    tout = sum((x.get("usage") or {}).get("out") or 0 for r in results for x in r["attempts"])
    cost = tin/1e6*1.00 + tout/1e6*3.20
    out = {"probe": "judge_json_stability", "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "judge": {"model": "anthropic/zai.glm-5", "args": {"reasoning_effort": "low", "max_tokens": 1024, "api_base": "http://127.0.0.1:8787"},
                     "system_prompt_sha256": digest(SYSTEM_PROMPT), "template": "tau2 NLAssertionsEvaluator (copied verbatim)"},
           "scope": {"splits": ["dev", "regression"], "distinct_tasks": len(prompts), "reps": a.reps,
                     "conversation": "fixed synthetic; assertions vary", "test_or_holdout": False},
           "n_calls": calls, "n_retries": retries, "n_errors": errors,
           "retry_rate": round(retries/calls, 4) if calls else None,
           "tokens": {"input": tin, "output": tout}, "cost_usd": round(cost, 7),
           "results": results}
    Path(a.out).write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(json.dumps({k: out[k] for k in ("n_calls","n_retries","n_errors","retry_rate","tokens","cost_usd")}, indent=1))

if __name__ == "__main__":
    main()
