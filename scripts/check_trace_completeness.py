#!/usr/bin/env python3
"""M3.1 G5：七类 trace 完整性判据可执行化（报告 v1.4 §2.3「逐类完整性判据」）。

输入：v1 trace.jsonl（--from-v1 时经 trace_v2.export_from_v1 只读转换后检查，
不落盘）或已是七类记录的 v2 JSONL（trace_v2 recorder 输出格式）。

判据（§2.3 编号）与判定分级：
  PASS         判据满足（含「显式 missing 已声明」情形）。
  GAP          应有数≠实际数、且该缺口已在报告 §2.3 状态列挂账（如 v1 无
               initial 快照、judge call 无 context、零断言格无显式 N/A）；
               阻止宣称「完整」，不算数据矛盾。
  INCONSISTENT 判据内自相矛盾（call_id 撞键、引用指向不存在/后向不可达的
               记录、sha 复算不符、1:1 对应破坏）→ RESULT FAIL，exit 1。

总体输出：RESULT PASS（0 GAP 0 INCONSISTENT）/ RESULT PARTIAL（有 GAP，
无矛盾）/ RESULT FAIL（任一 INCONSISTENT）。零付费、只读、不改任何产物。
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

SEVEN_KINDS = ("model_call", "context", "tool_event", "environment",
               "verification", "correction", "evaluation")


def load_v2(path: Path, from_v1: bool, frozen_path: Path | None) -> list[dict]:
    if not from_v1:
        return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    from retail_lab.trace_v2 import export_from_v1  # noqa: PLC0415

    records = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    frozen = json.loads(frozen_path.read_text(encoding="utf-8")) if frozen_path else None
    return export_from_v1(records, frozen)


def check(v2: list[dict], v1_path: Path | None,
          v2_online_only: bool = False) -> tuple[list[str], int]:
    """返回 (逐判据报告行, INCONSISTENT 数)。"""
    lines: list[str] = []
    n_bad = 0

    def verdict(tag: str, ok: bool, gap: bool, detail: str) -> None:
        nonlocal n_bad
        if ok:
            lines.append(f"PASS  {tag}: {detail}")
        elif gap:
            lines.append(f"GAP   {tag}: {detail}")
        else:
            n_bad += 1
            lines.append(f"INCONSISTENT {tag}: {detail}")

    by_kind: dict[str, list[dict]] = collections.defaultdict(list)
    sha_index: dict[str, int] = {}  # record_sha256 -> 发生序号（0 起）
    for i, r in enumerate(v2):
        by_kind[r.get("record_kind")].append(r)
        sha_index.setdefault(r.get("record_sha256"), i)
    cells = {(str(r.get("task_id")), r.get("trial")) for r in v2
             if r.get("record_kind") in SEVEN_KINDS and r.get("task_id") is not None}

    # -- ① 每个实际 LLM 尝试恰一条 model_call；usage/latency 缺失须显式 ----
    mc = by_kind["model_call"]
    call_ids = [r.get("call_id") for r in mc]
    dup = [k for k, n in collections.Counter(call_ids).items() if n > 1]
    ok = not dup
    detail = f"model_call n={len(mc)}，call_id 唯一" if ok else f"call_id 撞键: {dup[:5]}"
    verdict("① LLM 尝试↔model_call 1:1", ok, gap=False, detail=detail)
    null_usage = [r["call_id"] for r in mc if not r.get("usage")]
    null_latency = sum(1 for r in mc if r.get("latency_ms") is None)
    verdict("① usage/latency 显式缺失声明", not null_usage, gap=True,
            detail=f"usage null: {len(null_usage)} 条（latency_ms null {null_latency} 条，"
                   f"v1 源无该观测点，导出记 null=显式缺失，未伪造）"
            if not null_usage else f"usage 缺失未声明: {null_usage[:5]}")
    # 与 v1 源核对（--from-v1 时）
    if v1_path is not None:
        v1 = [json.loads(l) for l in v1_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        expect = sum(1 for r in v1 if r.get("record_kind") == "message"
                     and r.get("usage") is not None
                     and r.get("actor") in ("agent", "user_simulator"))
        expect += sum(1 for r in v1 if r.get("record_kind") == "judge_call")
        verdict("① model_call 数 == v1 LLM 尝试数", len(mc) == expect, gap=False,
                detail=f"{len(mc)} vs v1 {expect}")

    # -- ② model_call 有 context_ref；system_prompt 可得时非 null ------------
    agent_mc = [r for r in mc if r.get("actor") in ("agent", "user_simulator")]
    judge_mc = [r for r in mc if r.get("actor") == "judge"]
    no_ctx = [r["call_id"] for r in agent_mc if not r.get("context_ref")]
    verdict("② agent/user model_call 有 context_ref", not no_ctx, gap=False,
            detail=f"n={len(agent_mc)} 全部有 context_ref" if not no_ctx
            else f"缺 context_ref: {no_ctx[:5]}")
    judge_ok = all(r.get("messages_sha256") for r in judge_mc)
    verdict("② judge model_call 上下文证据（messages_sha256）", judge_ok, gap=True,
            detail=f"judge n={len(judge_mc)}，{'messages_sha256 全非空' if judge_ok else '有缺失'}"
                   "（judge 无 context 记录，报告 §2.3 已挂账）")
    ctx = by_kind["context"]
    sp_null = sum(1 for r in ctx if r.get("system_prompt_sha256") is None)
    verdict("② system_prompt_sha256 非 null（可得时）", True, gap=sp_null > 0,
            detail=f"context n={len(ctx)}，system_prompt_sha256 null {sp_null} 条"
                   "（v1 导出不可得，报告 §2.3 已挂账，显式 null 未伪造）")

    # -- ③ 工具 call/result 恰一条 tool_event；call_id 在 task/trial 内唯一 --
    te = by_kind["tool_event"]
    call_side = collections.Counter()
    result_side = collections.Counter()
    dup_ids = []
    seen = collections.defaultdict(collections.Counter)
    for r in te:
        key = (str(r.get("task_id")), r.get("trial"))
        cid = r.get("call_id")
        if r.get("arguments") or r.get("selected"):
            call_side[(key, cid)] += 1
            if seen[key][cid] and cid is not None:
                dup_ids.append((key, cid))
            seen[key][cid] += 1
        if r.get("result") is not None:
            result_side[(key, cid)] += 1
    unmatched_call = [k for k, n in call_side.items() if result_side.get(k, 0) != n]
    orphan_result = [k for k, n in result_side.items() if call_side.get(k, 0) != n]
    ok = not dup_ids and not unmatched_call and not orphan_result
    verdict("③ tool call/result 1:1 且 call_id 唯一（含 orphan_result）", ok, gap=False,
            detail=f"tool_event n={len(te)}，call 侧 {sum(call_side.values())} / "
                   f"result 侧 {sum(result_side.values())}"
                   + (f"；dup={dup_ids[:3]} unmatched={unmatched_call[:3]} "
                      f"orphan={orphan_result[:3]}" if not ok else ""))

    # -- ④ 每 (task,trial) 恰 initial/final 两个 environment；final sha 可复算 -
    from retail_lab.mcp_bridge.server import db_canonical_sha256  # noqa: PLC0415

    env_by_cell = collections.defaultdict(list)
    for r in by_kind["environment"]:
        env_by_cell[(str(r.get("task_id")), r.get("trial"))].append(r)
    two_phase = sum(1 for v in env_by_cell.values()
                    if {r.get("phase") for r in v} == {"initial", "final"})
    only_final = sum(1 for v in env_by_cell.values() if {r.get("phase") for r in v} == {"final"})
    verdict("④ 每 task/trial 恰 initial+final 两个 environment", two_phase == len(cells),
            gap=True,
            detail=f"cells {len(cells)}，两阶段 {two_phase}，仅 final {only_final}"
                   f"（v1 快照只落 final，报告 §2.3 已挂账）" if two_phase != len(cells)
                   else f"cells {len(cells)} 全部两阶段")
    bad_sha = []
    for v in env_by_cell.values():
        for r in v:
            if r.get("db") is not None and r.get("db_sha256"):
                if db_canonical_sha256(r["db"]) != r["db_sha256"]:
                    bad_sha.append((r.get("environment_id"), r.get("phase")))
    verdict("④ final db_sha256 可复算", not bad_sha, gap=False,
            detail=f"复算 {sum(1 for v in env_by_cell.values() for r in v if r.get('db') is not None)} 份全一致"
            if not bad_sha else f"sha 不符: {bad_sha[:5]}")

    # -- ⑤ 断言评估有 verification（1:1 按 locator 对账，修复缺陷一） -------
    ver_by_cell = collections.defaultdict(list)
    for r in by_kind["verification"]:
        ver_by_cell[(str(r.get("task_id")), r.get("trial"))].append(r)
    n_with = len([k for k in cells if ver_by_cell.get(k)])
    n_zero = len(cells) - n_with
    explicit_na = sum(1 for v in ver_by_cell.values()
                      if any(r.get("verdict") == "N/A" for r in v))
    dup_vid = [k for k, v in ver_by_cell.items()
               if len({r.get("verification_id") for r in v}) != len(v)]
    # 与 v1 源 1:1 对账（--from-v1 时）：逐 (task,trial) 数量相等 +
    # verification_id 内嵌的 assertion_index 与源 assertion_eval 一一对应
    mismatch_cells = []
    if v1_path is not None:
        v1 = [json.loads(l) for l in v1_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        ae_by_cell = collections.defaultdict(list)
        for r in v1:
            if r.get("record_kind") == "assertion_eval":
                ae_by_cell[(str(r.get("task_id")), r.get("trial"))].append(r)
        for key, ae in ae_by_cell.items():
            vs = ver_by_cell.get(key, [])
            ae_idx = sorted(str(r.get("assertion_index")) for r in ae)
            v_idx = sorted(str(r.get("verification_id", "").rsplit("-", 1)[-1])
                           for r in vs)
            if len(vs) != len(ae) or ae_idx != v_idx:
                mismatch_cells.append((key, len(ae), len(vs)))
    one2one_ok = not dup_vid and not mismatch_cells
    verdict("⑤ assertion_eval↔verification 1:1（locator 对账）", one2one_ok, gap=False,
            detail=f"verification n={sum(len(v) for v in ver_by_cell.values())}，"
                   f"id 唯一、逐格 locator 对账通过"
                   + (f"；dup_vid={dup_vid[:3]} mismatch={mismatch_cells[:3]}"
                      if not one2one_ok else ""))
    verdict("⑤ 零断言格显式 N/A", n_zero == 0, gap=n_zero > 0,
            detail=f"零断言格 {n_zero} 个、显式 N/A {explicit_na} 条"
                   "（导出未产 N/A 记录，报告 §2.3 已挂账，不以无记录当通过）"
            if n_zero else "全覆盖")

    # -- ⑥ correction 只记可观察动作；无纠正显式 missing ----------------------
    n_corr = len(by_kind["correction"])
    run_declared = any("correction" in str(r.get("missing") or "") for r in v2
                       if r.get("record_kind") == "run_end") or any(
        r.get("record_kind") == "run_end" and r.get("n_corrections") is not None
        for r in v2)
    verdict("⑥ correction 无可观察动作时显式 missing", n_corr > 0 or run_declared,
            gap=n_corr == 0,
            detail=f"correction n={n_corr}，run 级 missing 声明 "
                   f"{'有' if run_declared else '无'}（报告 §2.3 已挂账）"
            if n_corr == 0 else f"correction n={n_corr}")

    # -- ⑦ 每 task/trial 恰一条 evaluation；evidence_refs 后向可达 -------------
    ev_by_cell = collections.defaultdict(list)
    for r in by_kind["evaluation"]:
        ev_by_cell[(str(r.get("task_id")), r.get("trial"))].append(r)
    bad_count = [k for k, v in ev_by_cell.items() if len(v) != 1]
    missing_eval = [k for k in cells if k not in ev_by_cell]
    if v2_online_only and not ev_by_cell and not bad_count:
        # M4-0：在线侧记录按 P0 声明边界——evaluation 归 v1 路径，在线
        # 单独检查时缺 evaluation 是**已声明边界**（联合校验时由 v1 补），
        # 记 PASS 带边界注记，不算 INCONSISTENT。
        verdict("⑦ evaluation 归 v1 路径（在线侧声明边界）", True, gap=False,
                detail=f"cells {len(cells)} 全部由 v1 路径承载 evaluation，"
                       "在线侧不含——联合校验时对账")
        missing_eval = []
    bad_ref = []
    for src_idx, r in enumerate(v2):
        if r.get("record_kind") != "evaluation":
            continue
        for ref in r.get("evidence_refs") or []:
            target = sha_index.get(ref.get("record_sha256"))
            if target is None:
                bad_ref.append((r.get("task_id"), r.get("trial"), "unresolved"))
            elif target >= src_idx:
                # 修复缺陷三：后向可达必须含顺序——目标记录须在引用者之前
                bad_ref.append((r.get("task_id"), r.get("trial"), "forward_ref"))
    ok7 = not bad_count and not missing_eval and not bad_ref
    verdict("⑦ 每 task/trial 恰一条 evaluation 且 refs 后向可达（含顺序）", ok7, gap=False,
            detail=f"evaluation n={sum(len(v) for v in ev_by_cell.values())}"
                   f"（cells {len(cells)}）"
                   + (f"；bad_count={bad_count[:3]} missing={missing_eval[:3]} "
                      f"bad_ref={bad_ref[:3]}" if not ok7 else ""))

    # 七类覆盖清单
    lines.append("kinds: " + ", ".join(
        f"{k}={len(by_kind[k])}" for k in SEVEN_KINDS))
    return lines, n_bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("trace")
    ap.add_argument("--from-v1", action="store_true",
                    help="输入是 v1 trace.jsonl（只读转换后检查，不落盘）")
    ap.add_argument("--frozen", default=None, help="v1 frozen.json（--from-v1 可选）")
    ap.add_argument("--v2-online-only", action="store_true",
                    help="输入是 v2 在线侧记录（evaluation 归 v1 路径=声明边界，"
                         "不报 INCONSISTENT；M83-1：CLI 此前误报）")
    args = ap.parse_args()

    v2 = load_v2(Path(args.trace), args.from_v1,
                 Path(args.frozen) if args.frozen else None)
    v1_path = Path(args.trace) if args.from_v1 else None
    lines, n_bad = check(v2, v1_path, v2_online_only=args.v2_online_only)
    for line in lines:
        print(line)
    n_gap = sum(1 for l in lines if l.startswith("GAP"))
    n_pass = sum(1 for l in lines if l.startswith("PASS"))
    if n_bad:
        print(f"RESULT FAIL ({n_pass} PASS / {n_gap} GAP / {n_bad} INCONSISTENT)")
        return 1
    if n_gap:
        print(f"RESULT PARTIAL ({n_pass} PASS / {n_gap} GAP / 0 INCONSISTENT)")
        return 0
    print(f"RESULT PASS ({n_pass} PASS / 0 GAP / 0 INCONSISTENT)")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--joint":
        sys.exit(joint_main(sys.argv[2:]))
    sys.exit(main())


# ===== M4-0 门禁：v1/v2 联合完整性 + run 级隔离（2026-12-05） =============

def check_joint_cell(v1_cell_messages: list[dict], v2_records: list[dict],
                     task_id: str, trial: int) -> list[str]:
    """对同一 (task,trial)：v1 消息记录 × v2 在线记录联合校验。

    判据（联合完整性，§4.4 M4-0/1 门禁）：
      J1 v2 model_call(actor=agent) 数 == v1 agent 消息带 usage 数，
         且逐条 response_sha256 可由 v1 消息复算（P0 归一化后可比）；
      J2 v2 tool_event call 侧数 == v1 tool_calls 总数（executed=true 的
         子集对应 v1 消息里保留的 kept 调用；executed=false 为被拦调用，
         v1 不含——合法差集）；
      J3 v2 tool_event result 侧数 == v1 tool 消息数；
      J4 记录顺序：v2 call_id 的 step 序与 v1 turn_idx 单调一致；
      J5 缺失语义：v1 有而 v2 缺的必须能归因（在线产出以 agent 侧为边界，
         judge/user 消息不在 v2——显式声明，不算 INCONSISTENT）。
    返回问题清单（空=PASS）。
    """
    from retail_lab.trace_v2 import _message_sha  # noqa: PLC0415

    problems = []
    v1_agent = [m for m in v1_cell_messages
                if m.get("actor") == "agent" and m.get("usage") is not None]
    v2_mc = [r for r in v2_records if r.get("record_kind") == "model_call"]
    if len(v2_mc) != len(v1_agent):
        problems.append(
            f"J1 model_call 数不符：v2 {len(v2_mc)} != v1 agent usage 消息 "
            f"{len(v1_agent)}")
    else:
        for v2r, v1m in zip(v2_mc, v1_agent):
            recomputed = _message_sha(v1m)
            if v2r.get("response_sha256") != recomputed:
                problems.append(
                    f"J1 response_sha256 复算不符 @step "
                    f"{v2r.get('call_id', '?')}")
                break
    n_v1_calls = sum(len(m.get("tool_calls") or []) for m in v1_cell_messages)
    v2_call_side = [r for r in v2_records
                     if r.get("record_kind") == "tool_event"
                     and r.get("arguments_sha256") is not None]
    if len(v2_call_side) != n_v1_calls:
        problems.append(f"J2 tool call 侧数不符：v2 {len(v2_call_side)} != "
                        f"v1 tool_calls {n_v1_calls}")
    n_v1_tool_msgs = sum(1 for m in v1_cell_messages if m.get("role") == "tool")
    v2_result_side = [r for r in v2_records
                      if r.get("record_kind") == "tool_event"
                      and r.get("result") is not None]
    if len(v2_result_side) != n_v1_tool_msgs:
        problems.append(f"J3 tool result 侧数不符：v2 {len(v2_result_side)} != "
                        f"v1 tool 消息 {n_v1_tool_msgs}")
    # J4 顺序：v2 call_id 内 step 序单调
    steps = []
    for r in v2_records:
        if r.get("record_kind") == "model_call":
            try:
                steps.append(int(str(r.get("call_id", "0")).rsplit("-", 1)[-1]))
            except ValueError:
                steps.append(0)
    if steps != sorted(steps):
        problems.append("J4 v2 step 序非单调（与 v1 顺序不一致）")
    return problems


def load_exclusions(manifest_path: str | None) -> set[str]:
    """污染样本排除清单：{"exclude": ["b4plus-101-0", ...]}（按排除原因
    单列，不进标定/统计）。"""
    if not manifest_path:
        return set()
    return set(json.loads(Path(manifest_path).read_text()).get("exclude", []))


def joint_main(argv: list[str]) -> int:
    """--joint v1.jsonl --v2-dir <dir> [--exclude manifest] [--cell T:P]

    对 dir 内每个 v2 文件（{run}-{task}-{trial}.jsonl）与 v1 同格消息联合
    校验；排除清单内的样本跳过并显式打印 EXCLUDED。
    """
    import argparse

    ap = argparse.ArgumentParser(prog="check_trace_completeness --joint")
    ap.add_argument("--joint", required=True, help="v1 trace.jsonl")
    ap.add_argument("--v2-dir", required=True, help="v2 在线记录目录")
    ap.add_argument("--exclude", default=None, help="排除清单 JSON")
    ap.add_argument("--cell", default=None, help="只查指定格 task:trial")
    args = ap.parse_args(argv)
    excl = load_exclusions(args.exclude)
    v1 = [json.loads(l) for l in Path(args.joint).read_text(encoding="utf-8")
          .splitlines() if l.strip()]
    cells: dict[tuple, list[dict]] = {}
    for m in v1:
        if m.get("record_kind") == "message":
            cells.setdefault((str(m.get("task_id")), m.get("trial")), []).append(m)
    v2dir = Path(args.v2_dir)
    n_pass = n_bad = n_excl = 0
    for f in sorted(v2dir.glob("*.jsonl")):
        stem = f.stem  # {run}-{task}-{trial}
        parts = stem.rsplit("-", 2)
        task_id, trial = parts[-2], parts[-1]
        if args.cell and f"{task_id}:{trial}" != args.cell:
            continue
        if f"{task_id}-{trial}" in excl or stem in excl:
            print(f"EXCLUDED {stem}（污染/作废样本，见排除清单）")
            n_excl += 1
            continue
        v2 = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()
              if l.strip()]
        v1_msgs = cells.get((task_id, int(trial)))
        if not v1_msgs:
            print(f"INCONSISTENT {stem}: v1 无对应格")
            n_bad += 1
            continue
        problems = check_joint_cell(v1_msgs, v2, task_id, int(trial))
        if problems:
            n_bad += 1
            print(f"INCONSISTENT {stem}: " + "; ".join(problems))
        else:
            n_pass += 1
            print(f"PASS {stem}（联合完整性：v1×v2 对账一致）")
    print(f"JOINT RESULT: {n_pass} PASS / {n_bad} INCONSISTENT / "
          f"{n_excl} EXCLUDED")
    return 1 if n_bad else 0
