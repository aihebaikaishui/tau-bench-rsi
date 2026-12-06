#!/usr/bin/env python
"""E1 case_class 派生器（复核 84 M84-2 要求落盘）：从臂产物派生 §2.3 门禁分类。

口径：EV0 = 旧版 derived 字段原样；EV1 = fusion(det, judge=None, official) + classify；
EV2 = fusion(det, judge_out, official) + classify。official 分量（reward）参与 D1
——EV1 与 EV2 的 Bad 检出主要由官方分量驱动（正确叙事，非缺陷）。
"""
import json, glob, sys
sys.path.insert(0, 'src')
sys.path.insert(0, 'upstream/tau2-bench/src')
from retail_lab.m4_evaluator.deterministic import run_deterministic
from retail_lab.m4_evaluator import fusion as fusion_mod


def cs(cls):
    return cls[0].value if isinstance(cls, tuple) and hasattr(cls[0], 'value') else str(cls).split("'")[1]


def derive(pkgs_dir, cell_lookup, judge_results=None):
    """pkgs_dir=案例包目录；cell_lookup(case_id)->official reward 或 None；

    judge_results={case_id: judge_out}（EV2 用）。返回 {case_id: 结果}——
    正常为 case_class 字符串；**official 缺失（M85-2：EV1-inj 产物无官方
    reward 字段）时显式报 {"case_class": "INCOMPARABLE", "reason": …}**，
    不静默按 None→UNKNOWN 派生（round-4 M85-1 收口）。
    classify 消费 fused['defects']（round-3 起 fusion 合并 deterministic
    与 judge 升级 S0 缺陷——三臂口径统一）。
    """
    out = {}
    for p in sorted(glob.glob(pkgs_dir + '/*.json')):
        c = json.load(open(p))
        cid = c['case_id']
        official = cell_lookup(cid)
        if official is None:
            out[cid] = {"case_class": "INCOMPARABLE",
                        "reason": "official reward 缺失（产物无该字段或 "
                                  "cell 文件不可寻）——不可比，不静默派生"}
            continue
        msgs = [{'role': e['role'], 'content': e['content'],
                 'tool_calls': e.get('tool_calls'),
                 'tool_call_id': e.get('tool_call_id')} for e in c['evidence']
                if e['role'] in ('assistant', 'user', 'tool')]
        det = run_deterministic(msgs)
        jo = (judge_results or {}).get(cid)
        fused = fusion_mod.fuse(det, jo, official_reward=official)
        out[cid] = cs(fusion_mod.classify(fused['dimensions'],
                                          fused['defects']))
    return out


if __name__ == '__main__':
    arm = sys.argv[1]  # real | inj
    if arm == 'inj':
        # EV1-inj（M85-2：产物缺 official reward 字段）→ INCOMPARABLE 显式单列
        def lookup_missing(cid):
            return None  # 注入格的官方 reward 在 injections/*.json 而非 cells
        print(json.dumps(derive('experiments/m4-gold/packages_inj',
                                lookup_missing), ensure_ascii=False, indent=1))
    if arm == 'real':
        jr = {r['case_id']: r['judge'] for r in
              json.load(open('experiments/m4-gold/ev2/ev2_results.json'))['results']}

        def lookup(cid):
            return json.load(open(
                'experiments/m4-gold/collection/cells/b4plus-'
                + cid.split('b4p-')[1] + '.json'))['reward']
        print(json.dumps(derive('experiments/m4-gold/packages_full', lookup, jr),
                         ensure_ascii=False, indent=1))
