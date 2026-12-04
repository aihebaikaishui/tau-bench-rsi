#!/usr/bin/env python3
"""Zero-cost M3.1 transport-startup prototype.

Measures two things that are often conflated:
  1. DSH Node/profile startup (`dsh --profile headless --help`).
  2. Python MCP bridge cold start to initialize and to tools/list.
  3. Bridge connection reuse: one process for N requests vs N cold processes.

It deliberately does NOT measure DSH session replay.  The surviving M3-5
sessions are gone; replay must be instrumented in a new controlled run.  The
output labels every value with its boundary so it cannot be added to the
30.5s combined cold-start chain by accident.

No model/gateway call is made.  Output JSON only.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
NODE = Path('/Users/ghhe/Projects/my_github/kare_harness/.tools/node24/bin/node')
DSH = Path('/Users/ghhe/Projects/my_github/kare_harness/node_modules/@deepseek-ai/dsh/lib/bin.js')
PY = REPO / '.venv/bin/python'
TASK = '3:0'
NODE_N = 5
BRIDGE_N = 5
REUSE_N = 8


def stats(values):
    return {
        'seconds': [round(v, 6) for v in values],
        'n': len(values),
        'mean': round(statistics.mean(values), 6),
        'p50': round(statistics.median(values), 6),
        'min': round(min(values), 6),
        'max': round(max(values), 6),
    }


def node_startup():
    vals = []
    for _ in range(NODE_N):
        t0 = time.perf_counter()
        subprocess.run([str(NODE), str(DSH), '--profile', 'headless', '--help'],
                       cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        vals.append(time.perf_counter() - t0)
    return {'boundary': 'Popen(node dsh --profile headless --help) -> exit; includes Node + DSH profile load, no task/session', **stats(vals)}


def _spawn_bridge(state_dir: Path):
    env = dict(os.environ)
    env['RETAIL_MCP_TASK'] = TASK
    env['RETAIL_MCP_STATE_DIR'] = str(state_dir)
    return subprocess.Popen(
        [str(PY), '-m', 'retail_lab.mcp_bridge'],
        cwd=REPO, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, bufsize=1,
    )


def _send(proc, obj):
    proc.stdin.write(json.dumps(obj) + '\n')
    proc.stdin.flush()


def _read(proc):
    line = proc.stdout.readline()
    if not line:
        err = proc.stderr.read()[-2000:]
        raise RuntimeError(f'bridge closed; stderr={err}')
    return json.loads(line)


def _initialize(proc):
    _send(proc, {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
        'protocolVersion': '2024-11-05', 'capabilities': {},
        'clientInfo': {'name': 'm31-probe', 'version': '0'}}})
    _read(proc)
    _send(proc, {'jsonrpc': '2.0', 'method': 'notifications/initialized'})


def _tools_list(proc, req_id):
    _send(proc, {'jsonrpc': '2.0', 'id': req_id, 'method': 'tools/list', 'params': {}})
    return _read(proc)


def bridge_fresh():
    rows = []
    state_root = Path(tempfile.mkdtemp(prefix='m31-state-'))
    try:
        for i in range(BRIDGE_N):
            state = state_root / f'fresh-{i}'
            state.mkdir()
            t0 = time.perf_counter()
            proc = _spawn_bridge(state)
            try:
                _initialize(proc)
                t_init = time.perf_counter() - t0
                response = _tools_list(proc, 2)
                t_tools = time.perf_counter() - t0
                n_tools = len(response.get('result', {}).get('tools', []))
                rows.append({'init_s': t_init, 'tools_s': t_tools, 'n_tools': n_tools})
            finally:
                proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait()
    finally:
        shutil.rmtree(state_root, ignore_errors=True)
    return {
        'boundary': 'Popen(python -m retail_lab.mcp_bridge) -> initialize response / tools/list response; includes Python+tau2 import and RetailDB load',
        'init': stats([r['init_s'] for r in rows]),
        'tools': stats([r['tools_s'] for r in rows]),
        'n_tools': rows[0]['n_tools'] if rows else None,
        'rows': rows,
    }


def bridge_reuse():
    state_root = Path(tempfile.mkdtemp(prefix='m31-state-'))
    try:
        state = state_root / 'reuse'
        state.mkdir()
        t0 = time.perf_counter()
        proc = _spawn_bridge(state)
        try:
            _initialize(proc)
            t_init = time.perf_counter() - t0
            calls = []
            for i in range(REUSE_N):
                t = time.perf_counter()
                resp = _tools_list(proc, 10 + i)
                calls.append(time.perf_counter() - t)
            total = time.perf_counter() - t0
            n_tools = len(resp.get('result', {}).get('tools', []))
        finally:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()
    finally:
        shutil.rmtree(state_root, ignore_errors=True)
    return {
        'boundary': 'one bridge process: Popen -> initialize -> N tools/list; compare against N cold starts',
        'init_s': round(t_init, 6),
        'tools_list_s': stats(calls),
        'total_s': round(total, 6),
        'n_tools': n_tools,
        'note': 'tools/list is a capability read; it is not a tool execution and does not mutate state.',
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="output JSON path; default is a new timestamped file, never the locked reuse_results.json")
    args = ap.parse_args()
    locked = (REPO / 'experiments/m31-rework/reuse_results.json').resolve()
    if args.out:
        requested = Path(args.out)
        if not requested.is_absolute():
            requested = REPO / requested
        if requested.resolve() == locked:
            raise SystemExit('refusing to overwrite locked reuse_results.json; choose another --out path')
    result = {
        'schema_version': 'm31-reuse-prototype-v1',
        'repo': str(REPO),
        'zero_cost': True,
        'model_calls': 0,
        'node': node_startup(),
        'bridge_fresh': bridge_fresh(),
        'bridge_reuse': bridge_reuse(),
        'session_replay': {
            'measured': False,
            'reason': 'C-group /tmp DSH session archives are gone; replay requires a new instrumented DSH run with same-invocation start/end points.',
            'do_not_add_to': '30.5s combined cold-start chain',
        },
        'warning': 'These boundaries are not additive and are not the 30.5s Popen->seeded chain. Cross-sample means/medians cannot establish interval overlap; only same-invocation start/end points can. Do not call bridge numbers "the cold-start saving".',
    }
    if args.out:
        out = Path(args.out)
        if not out.is_absolute():
            out = REPO / out
    else:
        stamp = _dt.datetime.now(_dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        out = REPO / 'experiments/m31-rework' / f'reuse_results_{stamp}.json'
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f'WROTE {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
