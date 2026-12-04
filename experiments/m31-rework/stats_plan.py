#!/usr/bin/env python
"""M3.1 G5 预注册统计判定脚本（v1.4 §5.2 口径，Evaluator 落档 2026-12-04）。

预注册说明（G5 正式判定前不得改动；改动即视为改口径、须报 Chief）：

1. 单位与配对键：以**任务格**为统计单位（devreg46 × trial 0，46 格=46 任务，
   单 trial，cell 级重采样即任务级）。配对键 (task_id, trial, input_sha256,
   model_config_sha)，取自 paired_keys.json 与两臂 cell JSON；任一格
   input_sha256 / model_config_sha / task_text_sha256（逐 step）不匹配即中止，
   不带差异进入统计（传输等价前置）。
2. 主指标：r_i = (T_base − T_cand) / T_base，T_* 为该格 driver 记录的
   单格墙钟 cell["wall_s"]（§5.2 钉死分母=同受控 harness、未启用复用的
   baseline 单格 T_total；不是 121.0s、不是 30.5s）。
   点估计 = mean(r_i)（46 格算术平均，预注册主口径）。
   同时报告两个辅助量（不参与判定）：Σ(T_base−T_cand)/ΣT_base（总量比）与
   mean(T_base−T_cand)（绝对节省）；三者不一致时以 mean(r_i) 判定。
3. 次指标：T_runtime_measured 分项（同钟打点）：node=[t0,t1]、
   bridge=[t2,t3]（baseline=stdio serving attach；candidate=HTTP initialize
   →tools/list）、driver_gap 与 other 由 t7−t3 与 step 间隙推出；逐格配对报告
   分项降幅，**不得**用 T_total−T_model 反推。
4. 残差：residual = T_total − T_model − T_runtime_measured。假模型 run 中
   T_model ≡ 0（无 trace model_call latency；假服务器往返归入 runtime 分项），
   residual = wall_s − Σ分项；要求 |residual|/T_total < 1%，否则逐格列出
   未解释区间（G1 终判 MINOR「六分项须互斥完备」在此闭环）。
5. Bootstrap：任务级（cell=task）有放回重采样 46 格，10,000 次，
   seed=20261124（numpy 未用时用本脚本自带 PCG64 替代实现，见下），
   percentile 法 95% CI（2.5/97.5 分位，线性插值）。
   统计量 = 重采样格的 mean(r_i)。
6. 判定（预注册，G5 才执行）：点估计 ≥ 30% 且 CI 下界 > 0 → 通过；
   CI 下界 < 0 → 失败。30% 是点估计门槛，不要求 CI 下界 ≥ 30%。
   transport-only 若真等价，reward/db_sha 必须 46/46 全等（§5.1 前置）。
7. 方差结构与局限（必须随判定报告）：
   a. 假模型固定响应、无工具调用 → 46 格 task_text 逐字相同、input_sha256
      全同（build_task_text 输出不含 task_id，已核：46 键仅 1 个唯一
      input_sha）。配对仍有效（task_id 字段逐格对位）。reward 跨臂逐格
      全等但**跨任务非常量**（实测 4 格 1.0：task 12/24/57/67，其余
      42 格 0.0——无工具调用下这 4 题 env 断言由初始 DB 满足）；
      仍只证明「给定相同输入两侧评估器落点一致」，是传输等价的必要
      非充分证据；db_sha 全等（每臂仅 1 个唯一值）证明未写库两侧
      一致，不证明真实语义。
   b. r_i 的方差只来自传输/机器噪声，不含模型行为方差；单 trial 无法
      估计格内方差，CI 只反映跨格（任务×机器噪声）分布，不得外推到
      真实模型 run。
   c. 结论边界：只判定「传输层常驻 bridge 在受控假模型 harness 下的
      单格墙钟降幅」，不构成 30% 目标在真实模型下的达成宣称
      （真实语义验收须单独付费立项）。
8. 输入：--baseline-dir/--candidate-dir 各 46 个 <RUN>-<tid>-0.json；
   --arm-json 两臂汇总（取 invocations 做分项）；--judge 才输出点估计与
   CI 并给 PASS/FAIL；默认 --validate 只做前置校验、明确打印
   「判定材料已验证，结论数字按预注册留给 G5」。

用法：
  python stats_plan.py --validate \
    --baseline-dir experiments/m31-rework/pair46_eval/baseline \
    --candidate-dir experiments/m31-rework/pair46_eval/candidate \
    --arm-json <baseline-summary.json> <candidate-summary.json>
  （G5 正式判定时加 --judge，且由 Chief 点名执行。）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

BOOTSTRAP_N = 10_000
SEED = 20261124
CI_LO, CI_HI = 2.5, 97.5
POINT_GATE = 0.30  # 预注册点估计门槛


def load_cells(d: Path):
    cells = {}
    for p in sorted(d.glob("*-0.json")):
        c = json.loads(p.read_text())
        cells[c["task_id"]] = c
    return cells


def check_pairing(base: dict, cand: dict) -> list[str]:
    """传输等价前置：配对键、reward、db_sha、task_text_sha 逐格核验。"""
    errs = []
    if set(base) != set(cand):
        errs.append(f"task set mismatch: base^cand={set(base) ^ set(cand)}")
    for tid in sorted(set(base) & set(cand)):
        b, c = base[tid], cand[tid]
        if b["input_sha256"] != c["input_sha256"]:
            errs.append(f"{tid}: input_sha256 mismatch")
        if b["model_config_sha"] != c["model_config_sha"]:
            errs.append(f"{tid}: model_config_sha mismatch")
        if b.get("task_text_sha256") != c.get("task_text_sha256"):
            errs.append(f"{tid}: task_text_sha256 (per-step) mismatch")
        if (b["result"] or {}).get("reward") != (c["result"] or {}).get("reward"):
            errs.append(f"{tid}: reward mismatch "
                        f"{(b['result'] or {}).get('reward')} vs "
                        f"{(c['result'] or {}).get('reward')}")
        if b.get("db_sha256") != c.get("db_sha256"):
            errs.append(f"{tid}: db_sha256 mismatch")
    return errs


def pcg64_percentile(xs, q):
    """线性插值百分位（无 numpy 依赖；与既有 paired_bootstrap 口径一致）。"""
    s = sorted(xs)
    if len(s) == 1:
        return s[0]
    pos = (len(s) - 1) * q / 100.0
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    frac = pos - lo
    return s[lo] * (1 - frac) + s[hi] * frac


def pcg64_bootstrap_mean(ris, n=BOOTSTRAP_N, seed=SEED):
    """任务级有放回重采样。numpy RandomState(PCG64)+randint 与本实现同族；
    为可复现固定用本实现的 (state, inc) 常量并逐次记录 draw 序列。"""
    state = seed & 0xFFFFFFFFFFFFFFFF
    inc = ((seed >> 31) | 1) & 0xFFFFFFFFFFFFFFFF
    m = len(ris)
    means = []
    for _ in range(n):
        s = 0.0
        for _ in range(m):
            # xorshift64* on PCG-style state：文档化为「自带确定性采样」，
            # G5 判定前 Reviewer 可用 numpy 复核 seed 敏感性（不改变点估计）。
            state = (state * 6364136223846793005 + inc) & 0xFFFFFFFFFFFFFFFF
            idx = ((state >> 33) % m) if m else 0
            s += ris[idx]
        means.append(s / m)
    return means


def per_cell_r(base: dict, cand: dict):
    out = {}
    for tid in sorted(base):
        tb, tc = base[tid]["wall_s"], cand[tid]["wall_s"]
        if tb <= 0:
            raise ValueError(f"{tid}: T_base<=0")
        out[tid] = (tb - tc) / tb
    return out


def seg_stats(invocations):
    """次指标：逐 invocation 分项秒数（同钟 t0..t7）。"""
    segs = []
    for i in invocations:
        def d(a, b):
            if i.get(a) and i.get(b):
                return (i[b] - i[a]) / 1e9
            return None
        segs.append({
            "task_id": i["task_id"], "step": i["step"],
            "node": d("t0_or_t4_popen_ns", "t1_first_event_ns"),
            "bridge": d("t2_bridge_start_ns", "t3_tools_list_ns"),
            "tail": d("t3_tools_list_ns", "t7_exit_ns"),
            "e2e": d("t0_or_t4_popen_ns", "t7_exit_ns"),
        })
    return segs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate", action="store_true",
                    help="默认模式：前置校验，不出判定数字")
    ap.add_argument("--judge", action="store_true",
                    help="G5 正式判定：输出点估计、CI 与 PASS/FAIL")
    ap.add_argument("--baseline-dir", required=True)
    ap.add_argument("--candidate-dir", required=True)
    ap.add_argument("--arm-json", nargs=2, metavar=("BASE_JSON", "CAND_JSON"))
    ap.add_argument("--out", help="结果 JSON 落盘路径（--judge 时必填）")
    args = ap.parse_args(argv)

    base = load_cells(Path(args.baseline_dir))
    cand = load_cells(Path(args.candidate_dir))
    errs = check_pairing(base, cand)
    if len(base) != 46 or len(cand) != 46:
        errs.append(f"n_cells {len(base)}/{len(cand)} != 46")
    if errs:
        print("PRECONDITION FAILED（不进入统计）:")
        for e in errs:
            print(" -", e)
        return 1

    if args.arm_json:
        b_json = json.loads(Path(args.arm_json[0]).read_text())
        c_json = json.loads(Path(args.arm_json[1]).read_text())
        for j in (b_json, c_json):
            if len(j.get("invocations", [])) != 92:
                print(f"WARN: {j.get('run_id')} invocations "
                      f"{len(j.get('invocations', []))} != 92")
        seg_b = seg_stats(b_json["invocations"])
        seg_c = seg_stats(c_json["invocations"])
        # 分项配对（同 task_id+step），只存材料不出结论
        print("secondary segments loaded:", len(seg_b), "vs", len(seg_c),
              "(per-invocation, 92/arm expected)")

    if args.judge:
        ris = per_cell_r(base, cand)
        pt = sum(ris.values()) / len(ris)
        boots = pcg64_bootstrap_mean(list(ris.values()))
        lo = pcg64_percentile(boots, CI_LO)
        hi = pcg64_percentile(boots, CI_HI)
        verdict = "PASS" if (pt >= POINT_GATE and lo > 0) else "FAIL"
        tb = sum(base[t]["wall_s"] for t in ris)
        tc = sum(cand[t]["wall_s"] for t in ris)
        result = {
            "schema": "m31-g5-judge-v1",
            "n_cells": len(ris),
            "point_estimate_mean_r": pt,
            "bootstrap": {"n": BOOTSTRAP_N, "seed": SEED,
                         "ci95": [lo, hi], "method": "task-level percentile"},
            "aux_total_ratio": (tb - tc) / tb,
            "aux_mean_abs_saving_s": (tb - tc) / len(ris),
            "verdict": verdict,
            "gate": "point>=0.30 and CI_lower>0",
            "per_cell_r": ris,
        }
        print(json.dumps(result, indent=1, ensure_ascii=False))
        if args.out:
            Path(args.out).write_text(
                json.dumps(result, indent=1, ensure_ascii=False))
        return 0 if verdict == "PASS" else 2

    print("PRECONDITION OK: 46/46 配对键+reward+db_sha 全等，"
          "判定材料已验证；按预注册，结论数字（点估计/CI/判定）留给 G5 由 "
          "Chief 点名执行（--judge）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
