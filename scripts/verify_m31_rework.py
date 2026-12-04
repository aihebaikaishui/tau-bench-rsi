#!/usr/bin/env python3
"""Read-only acceptance checks for the M3.1 rework deliverable.

Checks:
  * baseline snapshot object exists in Git;
  * source/supplemental evidence hashes match the **snapshot blobs**, not the
    current working tree (DASHBOARD may legitimately move after the snapshot);
  * declared last_changed_commit matches the file's last commit at the snapshot;
  * delivery files (uncommitted report/prototype) hash-match the working tree;
  * report sections, prototype flags and Test/Holdout freeze.

No model/gateway call, no file write.  Exit 1 on the first failed check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REQUIRED_REPORT = [
    '四维差距矩阵', '修正后的时延账本', '七类 Trace', '五类干预',
    '故障注入', '30%', '停止条件', '66.2', '66.3', '舍入', '不能据此证明',
    '33bf9dc', 'aa868164', '9e429e5', 'T_runtime_measured', 'REPRODUCE.md', 'LLM 调用上限',
]
PROTO_REFS = {
    'node_p50': 1.055078,
    'bridge_init_p50': 4.668690,
    'bridge_tools_p50': 4.692534,
    'reuse_total': 6.674478,
    'reuse_tools_p50': 0.021047,
}
REQUIRED_PROTOTYPE = ['node', 'bridge_fresh', 'bridge_reuse', 'session_replay']
CLEAN_ENV = {k: v for k, v in os.environ.items() if not k.startswith('GIT_CONFIG_')}


def run(cmd, text=True):
    return subprocess.run(cmd, cwd=REPO, capture_output=True, text=text, env=CLEAN_ENV)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def check(condition, message):
    if not condition:
        print(f'FAIL {message}')
        raise SystemExit(1)
    print(f'PASS {message}')


def git_has_commit(commit: str) -> bool:
    return run(['git', 'cat-file', '-e', f'{commit}^{{commit}}']).returncode == 0


def git_blob_sha(commit: str, path: str) -> str:
    r = run(['git', 'show', f'{commit}:{path}'], text=False)
    if r.returncode != 0:
        raise SystemExit(f'FAIL cannot read {path} at {commit[:12]}: {r.stderr.decode(errors="replace")[:300]}')
    return sha256_bytes(r.stdout)


def git_last_at(commit: str, path: str) -> str | None:
    r = run(['git', 'log', '-1', '--format=%H', commit, '--', path])
    return r.stdout.strip() or None


def verify_entry(entry: dict, label: str, snapshot: str):
    path = entry.get('path')
    check(isinstance(path, str) and path, f'{label}: path present')
    expected = entry.get('sha256')
    revision = entry.get('revision') or (snapshot if label in ('source', 'supplemental') and entry.get('last_changed_commit') else None)
    if revision:
        actual = git_blob_sha(revision, path)
        check(expected == actual, f'{label}: {path} snapshot sha256 @{revision[:12]}')
        commit = entry.get('last_changed_commit')
        if commit:
            check(git_has_commit(commit), f'{label}: {path} commit object {commit[:12]}')
            check(git_last_at(revision, path) == commit, f'{label}: {path} last_changed_commit @{revision[:12]}')
    else:
        p = REPO / path
        check(p.is_file(), f'{label}: {path} working-tree file exists')
        check(expected == sha256_file(p), f'{label}: {path} working-tree sha256')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', default='docs/M3.1_EVIDENCE_MANIFEST.json')
    args = ap.parse_args()
    mpath = REPO / args.manifest
    check(mpath.is_file(), f'manifest exists: {args.manifest}')
    m = json.loads(mpath.read_text(encoding='utf-8'))
    snapshot = m.get('baseline_snapshot', '')
    check(bool(snapshot), 'manifest baseline_snapshot present')
    check(git_has_commit(snapshot), f'baseline snapshot {snapshot[:12]} exists in Git')
    audit = m.get('audit_snapshot', {})
    check(audit.get('commit', '').startswith('9e429e5'), 'manifest audit_snapshot 9e429e5 declared')
    check(audit.get('verified_locally') is False, 'manifest audit_snapshot marked not local')

    print('--- sources (snapshot blobs) ---')
    for e in m.get('sources', []):
        verify_entry(e, 'source', snapshot)
    print('--- supplemental (snapshot blobs / working-tree drafts) ---')
    for e in m.get('supplemental', []):
        verify_entry(e, 'supplemental', snapshot)
    print('--- delivery (working tree) ---')
    for e in m.get('delivery', []):
        verify_entry(e, 'delivery', snapshot)

    report = REPO / 'docs/M3.1_REWORK_REPORT.md'
    text = report.read_text(encoding='utf-8')
    for section in REQUIRED_REPORT:
        check(section in text, f'report section: {section}')

    proto = REPO / 'experiments/m31-rework/reuse_results.json'
    p = json.loads(proto.read_text(encoding='utf-8'))
    for key in REQUIRED_PROTOTYPE:
        check(key in p, f'prototype field: {key}')

    # G4 配对冻结清单（v1.4 §5.2 / manifest delivery.paired_keys）：
    # 工作树文件存在 + 与 manifest 声明 sha 一致 + 46 键数与结构校验。
    pk_path = REPO / 'experiments/m31-rework/paired_keys.json'
    check(pk_path.is_file(), 'paired_keys.json working-tree file exists')
    pk = json.loads(pk_path.read_text(encoding='utf-8'))
    pk_entry = next((e for e in m.get('delivery', [])
                     if e.get('id') == 'paired_keys'), None)
    check(pk_entry is not None, 'manifest delivery contains paired_keys entry')
    if pk_entry:
        check(pk_entry.get('sha256') == sha256_file(pk_path),
              'paired_keys.json sha256 matches manifest')
    check(pk.get('n') == 46 and len(pk.get('keys', [])) == 46,
          'paired_keys has 46 keys')
    check(all({'task_id', 'trial', 'input_sha256', 'model_config_sha'} <=
              set(k) for k in pk.get('keys', [])),
          'paired_keys key tuples complete')
    check(len({k['task_id'] for k in pk.get('keys', [])}) == 46,
          'paired_keys task_ids unique (46)')
    check(p['session_replay'].get('measured') is False, 'prototype: session_replay measured=false')
    check('Cross-sample' in p.get('warning', '') or 'cross-sample' in p.get('warning', ''), 'prototype: overlap inference warning')
    check(p.get('zero_cost') is True and p.get('model_calls') == 0, 'prototype: zero_cost/model_calls=0')
    actual = {
        'node_p50': p['node']['p50'],
        'bridge_init_p50': p['bridge_fresh']['init']['p50'],
        'bridge_tools_p50': p['bridge_fresh']['tools']['p50'],
        'reuse_total': p['bridge_reuse']['total_s'],
        'reuse_tools_p50': p['bridge_reuse']['tools_list_s']['p50'],
    }
    for key, expected in PROTO_REFS.items():
        check(abs(actual[key] - expected) < 1e-9, f'prototype JSON value: {key}={expected:.6f}')
        check(f'{expected:.6f}' in text, f'report references prototype value: {key}')
        check(f'{expected:.6f}' in (REPO / 'docs/M3.1_VALIDATION.md').read_text(encoding='utf-8'), f'validation references prototype value: {key}')

    # Test/Holdout must not have changed since the snapshot; compare the
    # working tree to the snapshot (read-only, no fetch).
    for split in ('data/splits/retail50', 'data/splits/official40'):
        r = run(['git', 'diff', '--quiet', snapshot, '--', split])
        check(r.returncode == 0, f'{split} unchanged since snapshot')

    print('RESULT PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
